import boto3
from datetime import date
from decimal import Decimal
from precheck import evaluate
REGION = "us-west-2"
ddb = boto3.resource("dynamodb", region_name=REGION)
ssm = boto3.client("ssm", region_name=REGION)
textract = boto3.client("textract", region_name=REGION)
bedrock_rt = boto3.client("bedrock-agent-runtime", region_name=REGION)
translate = boto3.client("translate", region_name=REGION)
def _p(n): return ssm.get_parameter(Name=n)["Parameter"]["Value"]
SERVICES = _p("/app/workshop/govease/services-table")
APPS = _p("/app/workshop/govease/applications-table")
DOCS_BUCKET = _p("/app/workshop/govease/documents-bucket")
CITIZENS = _p("/app/workshop/govease/citizens-table")
KB_ID = _p("/app/workshop/govease/knowledge-base-id")
def handler(event, context):
    # The Gateway passes "<target>___<tool>" in the client context; strip the target prefix.
    raw = context.client_context.custom["bedrockAgentCoreToolName"]
    tool = raw.split("___")[-1] if "___" in raw else raw.split("__")[-1]
    return TOOLS[tool](**event)
def _text(block, blocks):
    words = []
    for rel in block.get("Relationships", []):
        if rel["Type"] == "CHILD":
            words += [blocks[c]["Text"] for c in rel["Ids"] if blocks[c]["BlockType"] == "WORD"]
    return " ".join(words)
def _value_text(key_block, blocks):
    for rel in key_block.get("Relationships", []):
        if rel["Type"] == "VALUE":
            return _text(blocks[rel["Ids"][0]], blocks)
    return ""
def extract_document(document_key):
    r = textract.analyze_document(Document={"S3Object": {"Bucket": DOCS_BUCKET, "Name": document_key}}, FeatureTypes=["FORMS"])
    blocks = {b["Id"]: b for b in r.get("Blocks", [])}
    fields = {}
    for b in r.get("Blocks", []):
        if b["BlockType"] == "KEY_VALUE_SET" and "KEY" in b.get("EntityTypes", []):
            key = _text(b, blocks)
            if key:
                fields[key] = _value_text(b, blocks)
    return {"document_key": document_key, "fields": fields}
def _services():
    return ddb.Table(SERVICES).scan().get("Items", [])
def lookup_service(service_type):
    q = str(service_type).strip().lower()
    rows = _services()
    for r in rows:
        name = r.get("name", "").lower()
        if q == r["service_id"].lower() or (q and (q in name or name in q)):
            return r
    return {"error": "not found", "available_services": [{"service_id": r["service_id"], "name": r.get("name")} for r in rows]}
def check_documents(service_type, document_keys=None, citizen_id=""):
    """Pre-submission check: read each upload, compare it with the service's requirements, and say whether it is ready."""
    svc = lookup_service(service_type)
    if "error" in svc:
        return svc
    keys = [str(k) for k in (document_keys or [])][:8]
    docs = []
    for k in keys:
        try:
            docs.append({"key": k, "fields": extract_document(k)["fields"]})
        except Exception as e:   # a file that cannot be read counts as unreadable, never as passed
            docs.append({"key": k, "fields": {}})
    profile = get_citizen_profile(citizen_id) if citizen_id else None
    return evaluate(svc, docs, profile if profile and profile.get("found") else None)
def submit_application(service_type, form_data, citizen_id, document_keys=None):
    svc = lookup_service(service_type)
    sid = svc.get("service_id", service_type)
    check = check_documents(service_type, document_keys, citizen_id)
    if not check.get("ready"):   # the gate: nothing is written when a document is missing, expired or unreadable
        return {"error": "documents_not_ready", "submitted": False, "blocking": check.get("blocking", []), "next": check.get("next", "")}
    aid = f"APP-{citizen_id}-{sid}"
    try:
        ddb.Table(APPS).put_item(
            Item={"application_id": aid, "citizen_id": citizen_id, "service_id": sid, "status": "SUBMITTED",
                  "department": svc.get("department", ""), "submitted_date": date.today().isoformat()},
            ConditionExpression="attribute_not_exists(application_id)")
    except ddb.meta.client.exceptions.ConditionalCheckFailedException:
        return {"error": "already_submitted", "application_id": aid}   # never overwrite an existing application
    return {"application_id": aid, "service_id": sid, "timeline_days": svc.get("timeline_days")}
def check_status(application_id):
    return ddb.Table(APPS).get_item(Key={"application_id": application_id}).get("Item", {"error": "not found"})
def book_appointment(service_type, preferred_date):
    return {"confirmed": True, "service_type": service_type, "date": preferred_date}
def translate_text(text, target_language):
    r = translate.translate_text(Text=text, SourceLanguageCode="auto", TargetLanguageCode=target_language)
    return {"translated_text": r["TranslatedText"], "source_language": r["SourceLanguageCode"], "target_language": r["TargetLanguageCode"]}

# ---- tools added for the life-event concierge ------------------------------------------------
ORDER = {"SVC-ID-RENEW": 0, "SVC-ADDRESS-CHANGE": 1, "SVC-LICENSE-RENEW": 2, "SVC-VEHICLE-REG": 2}
# Dependencies from the requirements Knowledge Base: an address change comes before a license renewal or a
# vehicle transfer, and an expired national ID is renewed before anything else.
DEPENDS = {"SVC-ADDRESS-CHANGE": ["SVC-ID-RENEW"], "SVC-LICENSE-RENEW": ["SVC-ADDRESS-CHANGE"], "SVC-VEHICLE-REG": ["SVC-ADDRESS-CHANGE"]}
def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0
def get_citizen_profile(citizen_id):
    """Only the facts needed to pre-check an application. Never the ID number, never an address."""
    item = ddb.Table(CITIZENS).get_item(Key={"citizen_id": str(citizen_id)}).get("Item")
    if not item:
        return {"found": False}
    out = {"found": True, "name_on_id": str(item.get("id_full_name") or item.get("name") or ""),
           "has_emirates_id": bool(item.get("emirates_id")), "mobile_on_file": bool(item.get("mobile"))}
    exp = item.get("expiry_date")
    if exp:
        try:
            left = (date.fromisoformat(str(exp)) - date.today()).days
            out.update(id_expiry_date=str(exp), id_days_left=left,
                       id_status="expired" if left < 0 else "expiring_soon" if left <= 90 else "valid")
        except ValueError:
            out["id_status"] = "unknown"
    else:
        out["id_status"] = "unknown" if out["has_emirates_id"] else "no_id"
    return out
def sequence_services(service_ids):
    """Order a bundle by its dependencies and work out the total fee and the earliest finish."""
    rows, seen = {}, []
    for q in service_ids or []:
        svc = lookup_service(q)
        sid = svc.get("service_id")
        if sid and sid not in rows:
            rows[sid] = svc
            seen.append(sid)
    seen.sort(key=lambda x: ORDER.get(x, 9))
    finish = {}
    def done(sid):
        if sid not in finish:
            start = max([done(d) for d in DEPENDS.get(sid, []) if d in rows], default=0)
            finish[sid] = start + _int(rows[sid].get("timeline_days"))
        return finish[sid]
    order = [{"step": n + 1, "service_id": sid, "name": rows[sid].get("name"), "fee": _int(rows[sid].get("fee")),
              "timeline_days": _int(rows[sid].get("timeline_days")), "after": [d for d in DEPENDS.get(sid, []) if d in rows]}
             for n, sid in enumerate(seen)]
    return {"order": order, "total_fee": sum(o["fee"] for o in order),
            "earliest_completion_days": max([done(x) for x in seen], default=0),
            "rule": "Address change is filed before license renewal or vehicle transfer; an expired national ID is renewed first."}
def search_requirements(question):
    """Ground the pre-check in the requirements Knowledge Base (eligibility rules, common rejection reasons)."""
    r = bedrock_rt.retrieve(knowledgeBaseId=KB_ID, retrievalQuery={"text": str(question)[:500]},
                            retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": 3}})
    return {"excerpts": [x["content"]["text"][:900] for x in r.get("retrievalResults", [])]}
TOOLS = {"extract_document": extract_document, "lookup_service": lookup_service,
         "submit_application": submit_application, "check_status": check_status,
         "book_appointment": book_appointment, "translate_text": translate_text,
         "get_citizen_profile": get_citizen_profile, "check_documents": check_documents, "sequence_services": sequence_services, "search_requirements": search_requirements}
