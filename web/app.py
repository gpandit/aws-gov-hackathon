"""GovEase web UI: email one-time-password login (Amazon Cognito) and a proxy to the AgentCore runtime."""
import json
import os
import re
import secrets
import time
import uuid
from collections import defaultdict
from pathlib import Path

import boto3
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
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=8 * 3600)

idp = boto3.client("cognito-idp", region_name=REGION)  # unauthenticated auth calls use the app client id
admin = idp
agent = boto3.client("bedrock-agentcore", region_name=REGION)

PENDING = {}  # pending_id -> {"session", "email", "tries", "ts"}; Cognito's session token is too large for a cookie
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
    return send_from_directory("static", "login.html")


@app.get("/api/auth/me")
def me():
    u = current_user()
    return (jsonify(first_name=u["first_name"], last_name=u["last_name"], email=u["email"],
                    email_verified=bool(u.get("email_verified"))) if u
            else (jsonify(error="not signed in"), 401))


@app.post("/api/auth/start")
def auth_start():
    b = request.get_json(force=True, silent=True) or {}
    email = str(b.get("email", "")).strip().lower()
    first = str(b.get("first_name", "")).strip()
    last = str(b.get("last_name", "")).strip()
    if not EMAIL_RE.match(email) or not NAME_RE.match(first) or not NAME_RE.match(last):
        return jsonify(error="invalid_input"), 400
    if limited(("ip", request.remote_addr), 10) or limited(("email", email), 5):
        return jsonify(error="too_many_requests"), 429
    try:
        try:
            admin.admin_create_user(
                UserPoolId=POOL_ID, Username=email, MessageAction="SUPPRESS",
                UserAttributes=[{"Name": "email", "Value": email}, {"Name": "email_verified", "Value": "true"},
                                {"Name": "given_name", "Value": first}, {"Name": "family_name", "Value": last}])
            # Random permanent password that nobody sees: sign-in is by email code only.
            admin.admin_set_user_password(UserPoolId=POOL_ID, Username=email,
                                          Password=secrets.token_urlsafe(24) + "aA1!", Permanent=True)
        except ClientError as e:
            if e.response["Error"]["Code"] != "UsernameExistsException":
                raise
        r = idp.initiate_auth(ClientId=CLIENT_ID, AuthFlow="USER_AUTH",
                              AuthParameters={"USERNAME": email, "PREFERRED_CHALLENGE": "EMAIL_OTP"})
        if r.get("ChallengeName") == "SELECT_CHALLENGE":
            r = idp.respond_to_auth_challenge(ClientId=CLIENT_ID, ChallengeName="SELECT_CHALLENGE",
                                              Session=r["Session"],
                                              ChallengeResponses={"USERNAME": email, "ANSWER": "EMAIL_OTP"})
        if r.get("ChallengeName") != "EMAIL_OTP":
            return jsonify(error="unavailable"), 502
    except ClientError as e:
        app.logger.error("auth start failed: %s", e.response["Error"]["Code"])
        return jsonify(error="unavailable"), 502
    pid = secrets.token_urlsafe(24)
    PENDING[pid] = {"session": r["Session"], "email": email, "tries": 0, "ts": time.time()}
    session["pending"] = pid
    return jsonify(ok=True)


@app.post("/api/auth/verify")
def auth_verify():
    b = request.get_json(force=True, silent=True) or {}
    code = re.sub(r"\s", "", str(b.get("code", "")))
    p = PENDING.get(session.get("pending", ""))
    if not p or time.time() - p["ts"] > 600:
        return jsonify(error="expired"), 400
    if not re.fullmatch(r"\d{6,8}", code):
        return jsonify(error="invalid_code"), 400
    p["tries"] += 1
    if p["tries"] > 5:
        PENDING.pop(session.pop("pending", ""), None)
        return jsonify(error="too_many_attempts"), 429
    try:
        r = idp.respond_to_auth_challenge(
            ClientId=CLIENT_ID, ChallengeName="EMAIL_OTP", Session=p["session"],
            ChallengeResponses={"USERNAME": p["email"], "EMAIL_OTP_CODE": code})
    except ClientError as e:
        err = e.response["Error"]["Code"]
        app.logger.error("auth verify failed: %s", err)
        if err == "CodeMismatchException":
            p["session"] = e.response.get("Session", p["session"])  # Cognito issues a fresh session for a retry
            return jsonify(error="invalid_code"), 400
        PENDING.pop(session.pop("pending", ""), None)
        return jsonify(error="expired"), 400
    if "AuthenticationResult" not in r:
        return jsonify(error="invalid_code"), 400
    info = idp.get_user(AccessToken=r["AuthenticationResult"]["AccessToken"])
    attrs = {a["Name"]: a["Value"] for a in info["UserAttributes"]}
    PENDING.pop(session.pop("pending", ""), None)
    session.clear()
    session.permanent = True
    session["user"] = {"sub": attrs["sub"], "email": attrs.get("email", p["email"]),
                       "first_name": attrs.get("given_name", ""), "last_name": attrs.get("family_name", ""),
                       "email_verified": attrs.get("email_verified") == "true"}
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


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
