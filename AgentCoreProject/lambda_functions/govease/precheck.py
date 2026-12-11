"""Pre-submission document check. Pure rules, no AWS calls, so they can be tested on their own.

evaluate() compares the fields read from the citizen's uploads with what the service requires and
returns blocking problems (missing, expired, unreadable, wrong person) and warnings. An application
is ready only when there are no blocking problems.
"""
import re
from datetime import date, datetime

# required_documents values in the services table -> what the check calls them
ALIASES = {"expiring_id": "national_id", "national_id": "national_id", "passport_photo": "passport_photo",
           "lease_contract": "lease_contract", "existing_license": "business_license", "business_license": "business_license",
           "tax_clearance": "tax_clearance", "vehicle_title": "vehicle_title", "insurance": "insurance"}
# words in a file name, then in the field labels, that identify a document type (first match wins)
NAME_HINTS = (("national_id", ("national-id", "national_id", "emirates-id", "nationalid")), ("lease_contract", ("lease", "tenancy", "ejari")),
              ("business_license", ("license", "licence")), ("tax_clearance", ("tax",)), ("vehicle_title", ("vehicle", "title")),
              ("insurance", ("insurance",)), ("passport_photo", ("photo", "passport")))
FIELD_HINTS = (("lease_contract", ("tenant", "landlord", "monthly rent")), ("national_id", ("id number", "date of birth", "nationality")),
               ("business_license", ("license no", "licence no", "trade name")), ("tax_clearance", ("tax", "clearance")),
               ("vehicle_title", ("vin", "chassis", "plate")), ("insurance", ("policy", "insured")))
EXPIRY_WORDS = ("expiry", "expiration", "expires", "valid until", "valid to", "end date")
NAME_WORDS = ("full name", "name", "tenant", "holder", "owner", "insured")
DATE_FORMATS = ("%d %B %Y", "%d %b %Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%B %d, %Y", "%b %d, %Y")
LABEL = {"national_id": "National ID", "passport_photo": "Passport photo", "lease_contract": "Lease contract",
         "business_license": "Business license", "tax_clearance": "Tax clearance certificate", "vehicle_title": "Vehicle title",
         "insurance": "Insurance certificate"}


def parse_date(v):
    s = re.sub(r"\s+", " ", str(v or "")).strip(" :.,")
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def _norm(k):
    return re.sub(r"[^a-z0-9 ]", "", str(k).lower()).strip()


def _find(fields, words, exact=False):
    """First (label, value) whose label contains one of the words. Longest label first, so 'Full Name' beats 'Name'."""
    for k in sorted(fields, key=lambda x: -len(str(x))):
        n = _norm(k)
        if any((n == w) if exact else (w in n) for w in words):
            return k, fields[k]
    return None, None


def doc_type(key, fields):
    base = str(key).rsplit("/", 1)[-1].lower()
    for t, words in NAME_HINTS:
        if any(w in base for w in words):
            return t
    labels = " ".join(_norm(k) for k in fields)
    for t, words in FIELD_HINTS:
        if any(w in labels for w in words):
            return t
    return "unknown"


def _tokens(name):
    return {t for t in re.sub(r"[^\w ]", " ", str(name).lower()).split() if len(t) > 1}


def same_person(a, b):
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb and (ta <= tb or tb <= ta or len(ta & tb) >= 2))


def evaluate(service, docs, profile=None, today=None):
    """service: a services-table row. docs: [{"key", "fields"}]. profile: get_citizen_profile() output or None."""
    today = today or date.today()
    sid = service.get("service_id", "")
    required = [ALIASES.get(x.strip(), x.strip()) for x in str(service.get("required_documents", "")).split(",") if x.strip()]
    blocking, warnings, checked = [], [], []

    def block(doc, code, msg):
        blocking.append({"document": doc, "code": code, "message": msg})

    names = []
    for d in docs:
        key, fields = d.get("key", ""), d.get("fields") or {}
        demo = str(key).startswith("samples/")      # demonstration documents: dates and type count, names do not
        t = doc_type(key, fields)
        info = {"document_key": key, "type": t}
        if not fields:
            block(key, "unreadable", "No fields could be read from this document. Upload a clearer copy.")
            checked.append(info)
            continue
        if t == "unknown":
            warnings.append({"document": key, "code": "unrecognised", "message": "Could not tell what kind of document this is."})
        elif t not in required:
            warnings.append({"document": key, "code": "not_required", "message": f"{LABEL.get(t, t)} is not needed for this service."})
        ek, ev = _find(fields, EXPIRY_WORDS)
        if ek:
            exp = parse_date(ev)
            info["expiry_date"] = exp.isoformat() if exp else str(ev)
            if not exp:
                warnings.append({"document": key, "code": "date_unreadable", "message": f"Could not read the date in “{ek.strip(' :')}”."})
            elif exp < today and not (sid == "SVC-ID-RENEW" and t == "national_id"):   # an ID being renewed may already have lapsed
                block(key, "expired", f"{LABEL.get(t, 'This document')} expired on {exp.isoformat()}.")
            elif 0 <= (exp - today).days <= 30:
                warnings.append({"document": key, "code": "expiring_soon", "message": f"Expires on {exp.isoformat()}, within 30 days."})
        elif t in ("national_id", "lease_contract", "business_license", "insurance", "tax_clearance"):
            warnings.append({"document": key, "code": "no_expiry", "message": "No expiry date was found on this document."})
        nk, nv = _find(fields, NAME_WORDS)
        if nk and nv:
            info["name"] = nv
            if profile and profile.get("name_on_id") and t == "national_id" and not same_person(nv, profile["name_on_id"]):
                if demo:
                    warnings.append({"document": key, "code": "name_mismatch", "message": "Name differs from the account (demonstration document)."})
                else:
                    block(key, "name_mismatch", "The name on this document does not match the name on your account.")
            names.append((key, nv, demo))
        checked.append(info)

    # the people named on different documents must be the same person (demonstration documents excepted)
    real = [n for n in names if not n[2]]
    for k, n, _ in real[1:]:
        if not same_person(real[0][1], n):
            block(k, "name_mismatch", f"The name on this document differs from the name on {real[0][0].rsplit('/', 1)[-1]}.")
    if len(names) > len(real) and len({_norm(n) for _, n, _ in names}) > 1:
        warnings.append({"document": "", "code": "name_differs", "message": "Names differ between the demonstration documents. Not checked."})

    # every required document must be there; a valid national ID already on the citizen's profile counts
    given = {c["type"] for c in checked if c["type"] != "unknown"}
    missing = []
    for r in required:
        if r in given:
            continue
        if r == "national_id" and profile and profile.get("has_emirates_id"):
            st = profile.get("id_status")
            if st == "expired" and sid != "SVC-ID-RENEW":
                block("profile", "expired", f"The national ID on your profile expired on {profile.get('id_expiry_date')}. Renew it first.")
                continue
            if st in ("valid", "expiring_soon") or sid == "SVC-ID-RENEW":
                continue
        missing.append(r)
        block(r, "missing", f"{LABEL.get(r, r)} is required and was not provided.")
    return {"service_id": sid, "ready": not blocking, "blocking": blocking, "warnings": warnings, "checked": checked,
            "missing": missing, "required": required,
            "next": "All checks passed. Confirm with the citizen, then submit." if not blocking else
                    "Do NOT submit. Tell the citizen exactly what is missing or expired and what to do about it."}
