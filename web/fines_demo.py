"""Demo fines database (SQLite) used until the real fines source is connected.

Every fine type has references PREFIX-1001 to PREFIX-1100. Each has its own amount (where the fine has a range), issue date and location. Amounts are demo values:
edit them with any SQLite tool, e.g.  sqlite3 fines_demo.db "UPDATE fines SET amount = 350 WHERE fine_id='speeding' AND reference='SPD-1007'"
owner_eid is NULL for demo rows, so a reference is accepted for whichever Emirates ID is presenting it (the signed-in user's own ID,
or the ID entered for someone else). Set owner_eid to a 15-digit ID to tie a row to one person; other IDs then get "not found".
Delete fines_demo.db to rebuild it from the table below. Replace lookup() when the real source exists.
"""
import datetime
import random
import sqlite3
import time
from pathlib import Path
DB = Path(__file__).parent / "fines_demo.db"
FIRST, COUNT = 1001, 100  # references run from FIRST to FIRST + COUNT - 1
PLACES = {
    "road": ["Sheikh Zayed Road", "Al Khail Road", "Emirates Road (E611)", "Al Ittihad Road", "Jumeirah Beach Road", "Sheikh Mohammed bin Zayed Road",
             "Al Garhoud Bridge", "Business Bay Crossing", "Al Qudra Road", "Al Wasl Road"],
    "area": ["Al Barsha", "Deira", "Bur Dubai", "Jumeirah Lakes Towers", "Dubai Marina", "Downtown Dubai", "Al Karama", "Business Bay", "Al Quoz", "Mirdif"],
    "gate": ["Al Barsha toll gate", "Al Safa toll gate", "Al Maktoum Bridge toll gate", "Airport Tunnel toll gate", "Jebel Ali toll gate",
             "Al Mamzar North toll gate", "Al Garhoud Bridge toll gate"],
    "transit": ["Burj Khalifa / Dubai Mall Metro", "Union Metro", "BurJuman Metro", "Mall of the Emirates Metro", "Dubai Marina Tram",
                "Al Ghubaiba Bus Station", "Gold Souk Bus Station", "Al Quoz Bus Station"],
    "public": ["Al Rigga, Deira", "Jumeirah Beach", "Al Qusais", "Dubai Creek Park", "Al Warqa", "Mirdif", "Satwa", "Dubai Silicon Oasis"],
    "visa": ["GDRFA Dubai", "ICP Al Awir", "ICP online service"],
    "labor": ["MOHRE Dubai", "Establishment inspection, Al Quoz", "Establishment inspection, Deira", "MOHRE online complaint"],
}
PLACE_KIND = {"salik": "gate", "parking-unpaid": "area", "parking-illegal": "area", "parking-reserved": "area", "visa": "visa", "labor": "labor"}
def place_kind(fid):
    return PLACE_KIND.get(fid) or ("transit" if fid.startswith("pt-") else "public" if fid.startswith("hy-") else "road")
FIRST_DAY, DAYS = datetime.date(2026, 1, 1), 340  # issue dates are spread over this period
POLICE_FEE = 10  # AED, each for the knowledge fee and the innovation fee
# fine id -> (reference prefix, lowest amount, highest amount, step, Dubai Police adds the two fees). Equal low/high = fixed amount.
FINE_TYPES = {
    "speeding": ("SPD", 300, 3000, 50, True), "red-light": ("RLV", 1000, 1500, 50, True), "mobile-phone": ("MOB", 800, 800, 1, True),
    "seatbelt": ("SBT", 400, 400, 1, True), "tailgating": ("TLG", 400, 400, 1, True),
    "parking-unpaid": ("PKU", 100, 150, 10, False), "parking-illegal": ("PKI", 500, 500, 1, False), "parking-reserved": ("PKR", 1000, 1000, 1, False),
    "reckless": ("RCK", 2000, 5000, 100, True), "dui": ("DUI", 20000, 200000, 5000, True), "salik": ("SLK", 50, 500, 50, False),
    "pt-food": ("PTF", 100, 100, 1, False), "pt-ticket": ("PTT", 200, 200, 1, False), "pt-sleep": ("PTS", 300, 300, 1, False),
    "pt-damage": ("PTD", 2000, 2000, 1, False),
    "hy-litter": ("HYL", 500, 500, 1, False), "hy-vehicle": ("HYV", 1000, 1000, 1, False), "hy-broad": ("HYB", 100, 5000, 100, False),
    "hy-noise": ("HYN", 500, 1000, 50, False),
    "visa": ("VSA", 500, 10000, 500, False), "labor": ("LBR", 1000, 50000, 1000, False),
}
def normalize_ref(raw):
    return "".join(str(raw or "").split()).upper()
def _connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS fines (fine_id TEXT NOT NULL, reference TEXT NOT NULL, amount INTEGER NOT NULL,
                   police_fees INTEGER NOT NULL DEFAULT 0, owner_eid TEXT, issued_on TEXT, location TEXT, PRIMARY KEY (fine_id, reference))""")
    con.execute("""CREATE TABLE IF NOT EXISTS payments (receipt TEXT PRIMARY KEY, reference TEXT NOT NULL, fine_id TEXT NOT NULL, amount INTEGER NOT NULL,
                   emirates_id TEXT, method TEXT NOT NULL, email TEXT, paid_at INTEGER NOT NULL)""")
    if con.execute("SELECT COUNT(*) FROM fines").fetchone()[0] == 0:
        rows = []
        for fid, (prefix, low, high, step, police) in FINE_TYPES.items():
            rnd = random.Random(fid)  # same demo data every time the database is rebuilt
            places = PLACES[place_kind(fid)]
            for n in range(FIRST, FIRST + COUNT):
                amount = low if low == high else rnd.randrange(low, high + 1, step)
                issued = (FIRST_DAY + datetime.timedelta(days=rnd.randrange(DAYS))).isoformat()
                rows.append((fid, f"{prefix}-{n}", amount, int(police), None, issued, rnd.choice(places)))
        con.executemany("INSERT INTO fines VALUES (?,?,?,?,?,?,?)", rows)
        con.commit()
    return con
def lookup(ref, eid):
    """Return {"fine_id", "fine", "police_fees", "issued_on", "location"} if this reference exists and may be paid by this Emirates ID, else None.

    The prefix in the reference (SPD-, SLK-, ...) already identifies the fine type, so the type chosen on the page is not needed.
    eid may be None (demo: the signed-in user has no Emirates ID saved); only rows tied to an owner_eid then refuse.
    """
    con = _connect()
    try:
        row = con.execute("SELECT fine_id, amount, police_fees, owner_eid, issued_on, location FROM fines WHERE reference = ?", (normalize_ref(ref),)).fetchone()
    finally:
        con.close()
    if row is None or (row["owner_eid"] and row["owner_eid"] != eid):
        return None
    return {"fine_id": row["fine_id"], "fine": row["amount"], "police_fees": bool(row["police_fees"]),
            "issued_on": row["issued_on"], "location": row["location"]}
def breakdown(rec):
    items = [("fine", rec["fine"])]
    if rec["police_fees"]:
        items += [("knowledge_fee", POLICE_FEE), ("innovation_fee", POLICE_FEE)]
    return items
def record_payment(receipt, reference, fine_id, amount, eid, method, email):
    con = _connect()
    try:
        con.execute("INSERT INTO payments VALUES (?,?,?,?,?,?,?,?)", (receipt, reference, fine_id, amount, eid, method, email, int(time.time())))
        con.commit()
    finally:
        con.close()
