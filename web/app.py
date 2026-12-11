"""GovEase web UI: email one-time-password login (Amazon Cognito) and a proxy to the AgentCore runtime."""
import json
import os
import re
import secrets
import socket
import time
import uuid
from collections import defaultdict
from pathlib import Path

import boto3
import segno
import fines_demo
import mailer
from botocore.exceptions import ClientError
from flask import Flask, jsonify, redirect, request, send_from_directory, session

HERE = Path(__file__).parent
REGION = "us-west-2"


def _load_env():
    f = HERE / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()
POOL_ID = os.environ["COGNITO_POOL_ID"]
CLIENT_ID = os.environ["COGNITO_CLIENT_ID"]
RUNTIME_ARN = os.environ.get(
    "GOVEASE_RUNTIME_ARN",
    "arn:aws:bedrock-agentcore:us-west-2:540008094870:runtime/AgentCoreProject_default_GovEaseAgent-dt2bAJBoG8",
)
SAMPLES = [f"samples/{s}" for s in (
    "national-id.pdf", "lease-contract.pdf", "business-license.pdf",
    "tax-clearance-certificate.pdf", "insurance-certificate.pdf", "vehicle-title.pdf")]

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")
NAME_RE = re.compile(r"^[^\W\d_][\w .'\-\u0600-\u06FF]{0,59}$", re.UNICODE)

app = Flask(__name__, static_folder="static")
secret_file = HERE / ".secret_key"
if not secret_file.exists():
    secret_file.write_text(secrets.token_hex(32))
    secret_file.chmod(0o600)
app.secret_key = secret_file.read_text()
app.config.update(MAX_CONTENT_LENGTH=8 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=8 * 3600)

idp = boto3.client("cognito-idp", region_name=REGION)  # unauthenticated auth calls use the app client id
admin = idp
agent = boto3.client("bedrock-agentcore", region_name=REGION)

HITS = defaultdict(list)


def limited(key, limit=5, window=900):
    now = time.time()
    HITS[key] = [t for t in HITS[key] if now - t < window]
    if len(HITS[key]) >= limit:
        return True
    HITS[key].append(now)
    return False


def current_user():
    return session.get("user")


@app.get("/")
def home():
    return send_from_directory("static", "home.html")


@app.get("/app")
def portal():
    if not current_user():
        return redirect("/login")
    return send_from_directory("static", "index.html")


@app.get("/login")
def login_page():
    if current_user():  # already signed in: nothing to do here
        return redirect("/app")
    return send_from_directory("static", "login.html")


@app.get("/api/auth/me")
def me():
    u = current_user()
    return (jsonify(first_name=u["first_name"], last_name=u["last_name"], email=u["email"],
                    email_verified=bool(u.get("email_verified"))) if u
            else (jsonify(error="not signed in"), 401))


PW_MIN = 10


def password_problems(pw):
    """The same rule as the Cognito pool: 10+ characters, an uppercase letter and a number."""
    out = []
    if len(pw) < PW_MIN:
        out.append("length")
    if not re.search(r"[A-Z]", pw):
        out.append("upper")
    if not re.search(r"\d", pw):
        out.append("number")
    if len(pw) > 128:
        out.append("too_long")
    return out


def cognito_error(e):
    code = e.response["Error"]["Code"]
    app.logger.error("cognito error: %s", code)  # the code only: never the request or the user
    table = {"InvalidPasswordException": ("weak_password", 400), "UsernameExistsException": ("account_exists", 409),
             "CodeMismatchException": ("invalid_code", 400), "ExpiredCodeException": ("expired_code", 400),
             "NotAuthorizedException": ("invalid_credentials", 401), "UserNotConfirmedException": ("not_active", 403),
             "PasswordResetRequiredException": ("reset_required", 403), "LimitExceededException": ("too_many_requests", 429),
             "TooManyRequestsException": ("too_many_requests", 429), "TooManyFailedAttemptsException": ("too_many_requests", 429),
             "UserNotFoundException": ("invalid_credentials", 401), "InvalidParameterException": ("invalid_input", 400)}
    name, status = table.get(code, ("unavailable", 502))
    return jsonify(error=name), status


def body():
    return request.get_json(force=True, silent=True) or {}


def clean_email(v):
    v = str(v or "").strip().lower()
    return v if EMAIL_RE.match(v) else None


def guard(email):
    return limited(("ip", request.remote_addr), 20) or (email and limited(("email", email), 10))


@app.post("/api/auth/register")
def auth_register():
    b = body()
    email, first, last = clean_email(b.get("email")), str(b.get("first_name", "")).strip(), str(b.get("last_name", "")).strip()
    pw, confirm = str(b.get("password", "")), str(b.get("confirm", ""))
    if not email or not NAME_RE.match(first) or not NAME_RE.match(last):
        return jsonify(error="invalid_input"), 400
    if pw != confirm:
        return jsonify(error="password_mismatch"), 400
    if password_problems(pw):
        return jsonify(error="weak_password"), 400
    if guard(email):
        return jsonify(error="too_many_requests"), 429
    try:
        idp.sign_up(ClientId=CLIENT_ID, Username=email, Password=pw,
                    UserAttributes=[{"Name": "email", "Value": email}, {"Name": "given_name", "Value": first},
                                    {"Name": "family_name", "Value": last}])
    except ClientError as e:
        if e.response["Error"]["Code"] == "UsernameExistsException":
            try:  # an account that was never activated just gets a fresh code
                idp.resend_confirmation_code(ClientId=CLIENT_ID, Username=email)
                return jsonify(ok=True, resent=True)
            except ClientError:
                return jsonify(error="account_exists"), 409
        return cognito_error(e)
    return jsonify(ok=True)  # the account stays inactive until the emailed code is confirmed


@app.post("/api/auth/resend")
def auth_resend():
    email = clean_email(body().get("email"))
    if not email or guard(email):
        return jsonify(error="too_many_requests" if email else "invalid_input"), 429 if email else 400
    try:
        idp.resend_confirmation_code(ClientId=CLIENT_ID, Username=email)
    except ClientError as e:
        app.logger.error("resend: %s", e.response["Error"]["Code"])
    return jsonify(ok=True)  # same answer whether or not the account exists


@app.post("/api/auth/confirm")
def auth_confirm():
    b = body()
    email, code = clean_email(b.get("email")), re.sub(r"\s", "", str(b.get("code", "")))
    if not email or not re.fullmatch(r"\d{6}", code):
        return jsonify(error="invalid_code"), 400
    if guard(email):
        return jsonify(error="too_many_requests"), 429
    try:
        idp.confirm_sign_up(ClientId=CLIENT_ID, Username=email, ConfirmationCode=code)
    except ClientError as e:
        return cognito_error(e)
    return jsonify(ok=True)  # the account is now active


@app.post("/api/auth/login")
def auth_login():
    b = body()
    email, pw = clean_email(b.get("email")), str(b.get("password", ""))
    if not email or not pw or len(pw) > 256:
        return jsonify(error="invalid_credentials"), 401
    if guard(email):
        return jsonify(error="too_many_requests"), 429
    try:
        r = idp.initiate_auth(ClientId=CLIENT_ID, AuthFlow="USER_PASSWORD_AUTH",
                              AuthParameters={"USERNAME": email, "PASSWORD": pw})
        if "AuthenticationResult" not in r:
            return jsonify(error="unavailable"), 502
        info = idp.get_user(AccessToken=r["AuthenticationResult"]["AccessToken"])
    except ClientError as e:
        return cognito_error(e)
    attrs = {a["Name"]: a["Value"] for a in info["UserAttributes"]}
    session.clear()
    session.permanent = True
    session["user"] = {"sub": attrs["sub"], "email": attrs.get("email", email),
                       "first_name": attrs.get("given_name", ""), "last_name": attrs.get("family_name", ""),
                       "email_verified": attrs.get("email_verified") == "true"}
    return jsonify(ok=True)


@app.post("/api/auth/forgot")
def auth_forgot():
    email = clean_email(body().get("email"))
    if not email or guard(email):
        return jsonify(error="too_many_requests" if email else "invalid_input"), 429 if email else 400
    try:
        idp.forgot_password(ClientId=CLIENT_ID, Username=email)
    except ClientError as e:
        app.logger.error("forgot: %s", e.response["Error"]["Code"])
    return jsonify(ok=True)  # same answer whether or not the account exists


@app.post("/api/auth/reset")
def auth_reset():
    b = body()
    email, code = clean_email(b.get("email")), re.sub(r"\s", "", str(b.get("code", "")))
    pw, confirm = str(b.get("password", "")), str(b.get("confirm", ""))
    if not email or not re.fullmatch(r"\d{6}", code):
        return jsonify(error="invalid_code"), 400
    if pw != confirm:
        return jsonify(error="password_mismatch"), 400
    if password_problems(pw):
        return jsonify(error="weak_password"), 400
    if guard(email):
        return jsonify(error="too_many_requests"), 429
    try:
        idp.confirm_forgot_password(ClientId=CLIENT_ID, Username=email, ConfirmationCode=code, Password=pw)
    except ClientError as e:
        return cognito_error(e)
    return jsonify(ok=True)


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/samples")
def samples():
    return (jsonify(SAMPLES) if current_user() else (jsonify(error="not signed in"), 401))


@app.post("/api/chat")
def chat():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    body = request.get_json(force=True, silent=True) or {}
    prompt = str(body.get("prompt", "")).strip()
    if not prompt or len(prompt) > 4000:
        return jsonify(error="prompt must be 1-4000 characters"), 400
    payload = {"prompt": prompt, "actor_id": "USR-" + u["sub"]}
    key = body.get("document_key")
    if key:
        if key not in SAMPLES:
            return jsonify(error="unknown document"), 400
        payload["document_key"] = key
    sid = str(body.get("session_id") or uuid.uuid4())
    sid = (sid + "-" * 33)[:100] if len(sid) < 33 else sid[:100]
    try:
        r = agent.invoke_agent_runtime(agentRuntimeArn=RUNTIME_ARN, runtimeSessionId=sid,
                                       payload=json.dumps(payload).encode())
        text = r["response"].read().decode("utf-8")
        try:
            text = json.loads(text)
        except ValueError:
            pass
        return jsonify(reply=text, session_id=sid)
    except Exception as e:  # log the type only: messages can echo user data
        app.logger.error("invoke failed: %s", type(e).__name__)
        return jsonify(error=f"agent call failed ({type(e).__name__})"), 502


# ---------------------------------------------------------------------------------------------
# Network exposure. By default the server listens on this computer only. Set HOST=0.0.0.0 so a
# phone on the same Wi-Fi can open the scan page; even then, devices other than this computer
# can reach ONLY the phone scan page and its upload endpoint.
# ---------------------------------------------------------------------------------------------
PHONE_OK_PREFIXES = ("/scan/", "/api/scan/", "/static/logo.svg", "/static/fonts/")
LOCAL_ADDRS = {"127.0.0.1", "::1"}


@app.before_request
def restrict_remote_clients():
    if os.environ.get("ALLOW_LAN_FULL") == "1":  # trusted network only: lets a phone use the whole app
        return None
    if request.remote_addr not in LOCAL_ADDRS and not request.path.startswith(PHONE_OK_PREFIXES):
        return ("Not found", 404)


# ---------------------------------------------------------------------------------------------
# National ID renewal: read the Emirates ID number (phone handoff, upload, or manual entry)
# ---------------------------------------------------------------------------------------------
textract = boto3.client("textract", region_name=REGION)
SCANS = {}      # token -> {"sub", "ts", "tries", "status", "id"}   (in memory, 10 minute life)
FLOW = {}       # user sub -> {"emirates_id": "784..."}            (in memory)
SCAN_TTL = 600
EID_RE = re.compile(r"784\D{0,2}(\d{4})\D{0,2}(\d{7})\D{0,2}(\d)")


def luhn_ok(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d *= 2
            d -= 9 if d > 9 else 0
        total += d
    return total % 10 == 0


def clean_eid(raw):
    """Return the 15 digits of a valid Emirates ID number, else None."""
    d = re.sub(r"\D", "", str(raw or ""))
    if len(d) == 15 and d.startswith("784") and 1900 <= int(d[3:7]) <= 2100 and luhn_ok(d):
        return d
    return None


def fmt_eid(d):
    return f"{d[:3]}-{d[3:7]}-{d[7:14]}-{d[14]}"


def mask_eid(d):
    return f"784-****-*******-{d[14]}"


def is_image(b):
    return b[:3] == b"\xff\xd8\xff" or b[:8] == b"\x89PNG\r\n\x1a\n"


FIELD_LABELS = {  # field -> English label words printed on the card
    "full_name": ["full name", "name"],
    "date_of_birth": ["date of birth", "birth date", "dob"],
    "nationality": ["nationality"],
    "sex": ["sex", "gender"],
    "issue_date": ["issuing date", "issue date", "date of issue"],
    "expiry_date": ["expiry date", "date of expiry", "expiry", "expires"],
}
DATE_RES = [(re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})"), "dmy"), (re.compile(r"(\d{4})[/.\-](\d{1,2})[/.\-](\d{1,2})"), "ymd")]
TEXT_FIELDS = ("full_name", "nationality", "sex")
DATE_FIELDS = ("date_of_birth", "issue_date", "expiry_date")


def to_iso(v):
    for rx, order in DATE_RES:
        m = rx.search(str(v or ""))
        if m:
            a, b, c = (int(x) for x in m.groups())
            y, mo, d = (c, b, a) if order == "dmy" else (a, b, c)
            if 1900 <= y <= 2200 and 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{mo:02d}-{d:02d}"
    return None


def clean_text(v, limit=80):
    v = re.sub(r"[\x00-\x1f\x7f]", " ", str(v or ""))
    return re.sub(r"\s+", " ", v).strip(" :.-")[:limit]


def read_id_card(data):
    """OCR an ID photo. Returns {"id_number", "fields"} or None when no valid ID number is visible.
    The image is never stored or logged."""
    r = textract.analyze_document(Document={"Bytes": data}, FeatureTypes=["FORMS"])
    blocks = {b["Id"]: b for b in r.get("Blocks", [])}
    lines = [b["Text"] for b in r.get("Blocks", []) if b["BlockType"] == "LINE"]
    text = "\n".join(lines)
    number = None
    for m in EID_RE.finditer(text):
        number = clean_eid("784" + "".join(m.groups()))
        if number:
            break
    if not number:
        return None
    pairs = {}  # label printed on the card -> value
    for b in blocks.values():
        if b["BlockType"] == "KEY_VALUE_SET" and "KEY" in b.get("EntityTypes", []):
            key = _words(b, blocks)
            val = ""
            for rel in b.get("Relationships", []):
                if rel["Type"] == "VALUE":
                    val = _words(blocks[rel["Ids"][0]], blocks)
            if key:
                pairs[key.lower().strip(" :")] = val

    all_labels = [w for ws in FIELD_LABELS.values() for w in ws] + ["id number", "card number"]

    def is_label(t):
        t = t.lower().strip(" :.-")
        return any(t == w or t.startswith(w + " ") and len(t) < len(w) + 4 for w in all_labels)

    def candidates(labels):
        for lab in labels:  # 1) "Label: value" on one line
            for line in lines:
                m = re.search(rf"\b{re.escape(lab)}\b\s*[:\-]\s*(\S.*)$", line, re.I)
                if m:
                    yield m.group(1)
        for lab in labels:  # 2) the label alone on a line, value on the next line
            for n, line in enumerate(lines):
                if line.lower().strip(" :.-") == lab and n + 1 < len(lines):
                    yield lines[n + 1]
        for lab in labels:  # 3) a pair Textract recognised (it can pair the wrong neighbours, so it goes last)
            for k, v in pairs.items():
                if re.search(rf"\b{re.escape(lab)}\b", k) and v:
                    yield v

    def find(name, labels):
        for raw in candidates(labels):
            if name in DATE_FIELDS:
                if to_iso(raw):
                    return raw
            else:
                v = clean_text(raw)
                if v and not is_label(v) and not to_iso(v) and not EID_RE.search(v):
                    return raw
        return ""

    fields = {}
    for name, labels in FIELD_LABELS.items():
        raw = find(name, labels)
        v = to_iso(raw) if name in DATE_FIELDS else clean_text(raw)
        if v:
            fields[name] = v
    return {"id_number": fmt_eid(number), "fields": fields}


def _words(block, blocks):
    out = []
    for rel in block.get("Relationships", []):
        if rel["Type"] == "CHILD":
            out += [blocks[c]["Text"] for c in rel["Ids"] if blocks[c]["BlockType"] == "WORD"]
    return " ".join(out)


def clean_fields(raw):
    """Validate user-confirmed fields before they are saved."""
    out = {}
    raw = raw if isinstance(raw, dict) else {}
    for k in TEXT_FIELDS:
        v = clean_text(raw.get(k))
        if v:
            out[k] = v
    for k in DATE_FIELDS:
        v = to_iso(raw.get(k))
        if v:
            out[k] = v
    return out


def purge_scans():
    now = time.time()
    for t in [t for t, v in SCANS.items() if now - v["ts"] > SCAN_TTL]:
        SCANS.pop(t, None)


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("10.255.255.255", 1))
            return sk.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def base_url():
    env = os.environ.get("PUBLIC_BASE_URL")
    if env:
        return env.rstrip("/")
    host = request.host.split(":")[0]
    port = request.host.split(":")[1] if ":" in request.host else "80"
    if host in ("localhost", "127.0.0.1"):
        host = lan_ip()
    return f"http://{host}:{port}"


@app.get("/service/id-renewal")
def id_renewal_page():
    if not current_user():
        return redirect("/login")
    return send_from_directory("static", "id_renewal.html")


@app.get("/service/fines")
def fines_page():
    if not current_user():
        return redirect("/login")
    return send_from_directory("static", "fines.html")
@app.get("/scan/<token>")
def scan_page(token):
    return send_from_directory("static", "scan.html")


MOBILE_UA = re.compile(r"Android|iPhone|iPad|iPod|Mobi", re.I)


@app.post("/api/id/scan/new")
def scan_new():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    # The phone handoff is for desktop browsers. A phone scans directly on its own page.
    if MOBILE_UA.search(request.headers.get("User-Agent", "")) or request.headers.get("Sec-CH-UA-Mobile") == "?1":
        return jsonify(error="desktop_only"), 400
    purge_scans()
    if limited(("scan-new", u["sub"]), 12):
        return jsonify(error="too_many_requests"), 429
    token = secrets.token_urlsafe(24)
    SCANS[token] = {"sub": u["sub"], "ts": time.time(), "tries": 0, "status": "waiting", "card": None}
    url = f"{base_url()}/scan/{token}"
    qr = segno.make(url, error="m").svg_data_uri(scale=6, dark="#003735", border=2)
    reachable = os.environ.get("HOST", "127.0.0.1") != "127.0.0.1" or bool(os.environ.get("PUBLIC_BASE_URL"))
    return jsonify(token=token, url=url, qr=qr, expires_in=SCAN_TTL, reachable=reachable)


@app.get("/api/id/scan/<token>/status")
def scan_status(token):
    u = current_user()
    v = SCANS.get(token)
    if not u or not v or v["sub"] != u["sub"] or time.time() - v["ts"] > SCAN_TTL:
        return jsonify(status="expired"), 404
    if v["status"] == "done":
        return jsonify(status="done", **v["card"])
    return jsonify(status=v["status"], expires_in=int(SCAN_TTL - (time.time() - v["ts"])))


@app.post("/api/scan/<token>")  # called by the phone: no login, the one-time token is the credential
def scan_upload(token):
    purge_scans()
    v = SCANS.get(token)
    if not v or v["status"] != "waiting":
        return jsonify(error="expired"), 404
    if limited(("scan-up", request.remote_addr), 30):
        return jsonify(error="too_many_requests"), 429
    v["tries"] += 1
    if v["tries"] > 5:
        SCANS.pop(token, None)
        return jsonify(error="too_many_attempts"), 429
    f = request.files.get("image")
    data = f.read() if f else b""
    if not data or not is_image(data):
        return jsonify(error="bad_image"), 400
    try:
        card = read_id_card(data)
    except Exception as e:
        app.logger.error("scan read failed: %s", type(e).__name__)
        return jsonify(error="unavailable"), 502
    if not card:
        return jsonify(error="not_found"), 422
    v["status"], v["card"] = "done", card
    return jsonify(ok=True)


@app.post("/api/id/read")  # same device: upload or camera photo while signed in
def id_read():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    if limited(("id-read", u["sub"]), 20):
        return jsonify(error="too_many_requests"), 429
    f = request.files.get("image")
    data = f.read() if f else b""
    if not data or not is_image(data):
        return jsonify(error="bad_image"), 400
    try:
        card = read_id_card(data)
    except Exception as e:
        app.logger.error("id read failed: %s", type(e).__name__)
        return jsonify(error="unavailable"), 502
    return (jsonify(**card) if card else (jsonify(error="not_found"), 422))


citizens = boto3.resource("dynamodb", region_name=REGION).Table(
    boto3.client("ssm", region_name=REGION).get_parameter(Name="/app/workshop/govease/citizens-table")["Parameter"]["Value"])
ID_ATTRS = ("emirates_id", "id_full_name", "date_of_birth", "nationality", "sex", "issue_date", "expiry_date", "id_saved_at")


def citizen_key(u):
    return {"citizen_id": "USR-" + u["sub"]}  # same id the agent receives as actor_id


@app.post("/api/id/confirm")
def id_confirm():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    b = body()
    d = clean_eid(b.get("id_number"))
    if not d:
        return jsonify(error="invalid_id"), 400
    f = clean_fields(b.get("fields"))
    item = {"emirates_id": d, "id_saved_at": int(time.time()), "name": f"{u['first_name']} {u['last_name']}".strip(),
            "contact": u["email"]}
    if "full_name" in f:
        item["id_full_name"] = f.pop("full_name")
    item.update(f)
    names = {f"#a{i}": k for i, k in enumerate(item)}
    vals = {f":v{i}": v for i, v in enumerate(item.values())}
    citizens.update_item(Key=citizen_key(u), ExpressionAttributeNames=names, ExpressionAttributeValues=vals,
                         UpdateExpression="SET " + ", ".join(f"#a{i} = :v{i}" for i in range(len(item))))
    if b.get("token"):
        SCANS.pop(str(b["token"]), None)
    return jsonify(ok=True, masked=mask_eid(d))


@app.get("/api/profile")
def profile():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    item = citizens.get_item(Key=citizen_key(u)).get("Item", {})
    id_info = None
    if item.get("emirates_id"):
        id_info = {k: item[k] for k in ("id_full_name", "date_of_birth", "nationality", "sex", "issue_date", "expiry_date") if k in item}
        id_info["id_number"] = mask_eid(item["emirates_id"])
        id_info["saved_at"] = int(item.get("id_saved_at", 0))
    return jsonify(first_name=u["first_name"], last_name=u["last_name"], email=u["email"],
                   email_verified=bool(u.get("email_verified")), id=id_info, address=address_of(item))


@app.delete("/api/profile/id")
def profile_delete_id():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    names = {f"#a{i}": k for i, k in enumerate(ID_ATTRS)}
    citizens.update_item(Key=citizen_key(u), ExpressionAttributeNames=names,
                         UpdateExpression="REMOVE " + ", ".join(names))
    FLOW.pop(u["sub"], None)
    return jsonify(ok=True)


@app.get("/profile")
def profile_page():
    if not current_user():
        return redirect("/login")
    return send_from_directory("static", "profile.html")


EMIRATES = ("Abu Dhabi", "Dubai", "Sharjah", "Ajman", "Umm Al Quwain", "Ras Al Khaimah", "Fujairah")
ADDR_ATTRS = ("address_line", "address_area", "address_emirate", "address_saved_at")
def address_of(item):
    if not item.get("address_line"):
        return None
    return {"line": item["address_line"], "area": item.get("address_area", ""), "emirate": item.get("address_emirate", ""),
            "saved_at": int(item.get("address_saved_at", 0))}
@app.get("/service/address-change")
def address_change_page():
    if not current_user():
        return redirect("/login")
    return send_from_directory("static", "address_change.html")
@app.get("/api/address")
def address_get():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    return jsonify(address=address_of(citizens.get_item(Key=citizen_key(u)).get("Item", {})))
@app.post("/api/address")  # the user has seen the map and confirmed: only now is the address saved
def address_save():
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    b = body()
    line, area, emirate = clean_text(b.get("line"), 120), clean_text(b.get("area"), 80), str(b.get("emirate") or "")
    if len(line) < 3 or emirate not in EMIRATES or b.get("confirmed") is not True:
        return jsonify(error="invalid_address"), 400
    item = {"address_line": line, "address_area": area, "address_emirate": emirate, "address_saved_at": int(time.time())}
    names = {f"#a{i}": k for i, k in enumerate(item)}
    vals = {f":v{i}": v for i, v in enumerate(item.values())}
    citizens.update_item(Key=citizen_key(u), ExpressionAttributeNames=names, ExpressionAttributeValues=vals,
                         UpdateExpression="SET " + ", ".join(f"#a{i} = :v{i}" for i in range(len(item))))
    return jsonify(ok=True, address=address_of(item))
REF_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-/]{3,29}$")
def resolve_fine(u, b):
    """Shared by lookup and pay: return (record, emirates_id, None) or (None, None, error response)."""
    ref = fines_demo.normalize_ref(b.get("reference"))
    if not REF_RE.match(ref):
        return None, None, (jsonify(error="invalid_input"), 400)
    if b.get("payer") == "other":
        eid = clean_eid(b.get("emirates_id"))
        if not eid:
            return None, None, (jsonify(error="invalid_id"), 400)
    elif b.get("payer") == "self":
        try:
            eid = citizens.get_item(Key=citizen_key(u)).get("Item", {}).get("emirates_id")
        except ClientError:
            eid = None
        # Demo: with no ID saved, the reference is still accepted for the signed-in user.
    else:
        return None, None, (jsonify(error="invalid_input"), 400)
    rec = fines_demo.lookup(ref, eid)
    # One answer for "no such reference" and "reference is tied to a different ID", so IDs cannot be probed.
    if not rec:
        return None, None, (jsonify(error="not_found"), 404)
    rec["reference"] = ref
    return rec, eid, None
@app.post("/api/fines/lookup")
def fines_lookup():
    """Match a fine reference number to an Emirates ID (the user's own, or one entered for someone else) and return the amount due."""
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    if limited(("fines", u["sub"]), 30):
        return jsonify(error="too_many_requests"), 429
    rec, eid, err = resolve_fine(u, body())
    if err:
        return err
    items = fines_demo.breakdown(rec)
    return jsonify(ok=True, fine_id=rec["fine_id"], reference=rec["reference"], currency="AED", total=sum(a for _, a in items),
                   items=[{"type": t, "amount": a} for t, a in items], emirates_id=mask_eid(eid) if eid else None,
                   issued_on=rec["issued_on"], location=rec["location"])
PAY_METHODS = {"apple_pay": "Apple Pay", "google_pay": "Google Pay", "card": "Credit / debit card"}
@app.post("/api/fines/pay")
def fines_pay():
    """Demo payment: any method is accepted. Records the payment and emails a confirmation to the signed-in user."""
    u = current_user()
    if not u:
        return jsonify(error="not signed in"), 401
    if limited(("fines-pay", u["sub"]), 20):
        return jsonify(error="too_many_requests"), 429
    b = body()
    method = b.get("method")
    if method not in PAY_METHODS:
        return jsonify(error="invalid_input"), 400
    rec, eid, err = resolve_fine(u, b)  # the amount is looked up again here, never taken from the browser
    if err:
        return err
    if rec["reference"].endswith("3"):  # demo rule: every reference ending in 3 is declined
        return jsonify(error="declined"), 402
    total = sum(a for _, a in fines_demo.breakdown(rec))
    receipt = "RCT-" + secrets.token_hex(4).upper()
    fines_demo.record_payment(receipt, rec["reference"], rec["fine_id"], total, eid, method, u["email"])
    masked = mask_eid(eid) if eid else "your signed-in account"
    status = mailer.send(u["email"], f"GovEase payment confirmation {receipt}",
                         f"Hello {u['first_name']},\n\nYour fine payment was received.\n\nReceipt number: {receipt}\n"
                         f"Reference number: {rec['reference']}\nFine: {rec['fine_id']}\nEmirates ID: {masked}\n"
                         f"Amount paid: AED {total:,}\nPaid with: {PAY_METHODS[method]}\n\nThis is a demo payment. No money was taken.\n")
    return jsonify(ok=True, receipt=receipt, total=total, currency="AED", method=method, email=u["email"], email_status=status)
if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)))
