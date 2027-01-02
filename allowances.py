"""Paid vehicle periods. Call reserve inside the listing write transaction."""
from datetime import datetime, timedelta, timezone

STARTER = ("starter-weekly", "starter-monthly")
DAYS = {"starter-weekly": 7, "starter-monthly": 30, "private-7": 7, "private-30": 30}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def end(plan, start):
    return (datetime.fromisoformat(start).astimezone(timezone.utc) +
            timedelta(days=DAYS[plan])).isoformat(timespec="microseconds")


def initialize(db, sqlite=False):
    if sqlite:
        for table, fields in (("listing_payments", {"customer_id": "TEXT", "slots_used": "INTEGER NOT NULL DEFAULT 0",
                                                   "expires_at": "TEXT"}), ("listings", {"expires_at": "TEXT"})):
            existing = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
            for name, sql_type in fields.items():
                if name not in existing:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")
        db.execute("""CREATE TABLE IF NOT EXISTS vehicle_submissions (
            customer_id TEXT NOT NULL, submission_id TEXT NOT NULL, listing_id TEXT UNIQUE NOT NULL,
            payment_reference TEXT NOT NULL, PRIMARY KEY(customer_id,submission_id))""")
    # Only link historical cars when the original transaction timestamp and email agree.
    for p in db.execute("""SELECT * FROM listing_payments WHERE expires_at IS NULL
                         AND status IN ('used','paid') AND verified_at IS NOT NULL""").fetchall():
        if p["plan"] not in DAYS:
            continue
        expiry = end(p["plan"], p["verified_at"])
        cars = db.execute("""SELECT id, customer_id FROM listings WHERE kind='cars'
                            AND created_at=? AND seller_email=?""", (p["consumed_at"], p["email"])).fetchall()
        owner = cars[0]["customer_id"] if len(cars) == 1 else None
        db.execute("""UPDATE listing_payments SET customer_id=COALESCE(customer_id,?), expires_at=?,
                   slots_used=? WHERE reference=? AND expires_at IS NULL""",
                   (owner, expiry, int(p["status"] == "used"), p["reference"]))
        for car in cars:
            db.execute("UPDATE listings SET expires_at=? WHERE id=? AND expires_at IS NULL", (expiry, car["id"]))


def current(db, customer):
    if not customer:
        return None
    return db.execute("""SELECT * FROM listing_payments WHERE customer_id=? AND seller_type=?
        AND email=? AND plan IN ('starter-weekly','starter-monthly') AND status IN ('paid','used')
        AND slots_used<10 AND expires_at>? ORDER BY expires_at,reference LIMIT 1""",
        (customer["id"], customer["category"], customer["email"], now())).fetchone()


def status(row):
    return "expired" if row["expires_at"] and row["expires_at"] <= now() else row["status"]


class Unavailable(Exception):
    pass


def reserve(db, reference, customer, role, email, listing, submission, stamp):
    p = db.execute("SELECT * FROM listing_payments WHERE reference=?", (reference,)).fetchone()
    if not p or p["seller_type"] != role or p["email"] != email or (
            p["customer_id"] and (not customer or customer["id"] != p["customer_id"])):
        raise Unavailable()
    limit = 10 if p["customer_id"] and p["plan"] in STARTER else 1
    updated = db.execute("""UPDATE listing_payments SET slots_used=slots_used+1, status='used',
        consumed_at=COALESCE(consumed_at,?) WHERE reference=? AND expires_at>? AND slots_used<?
        AND (status='paid' OR (status='used' AND slots_used>0))""", (stamp, reference, now(), limit))
    if updated.rowcount != 1:
        raise Unavailable()
    if customer:
        db.execute("INSERT INTO vehicle_submissions VALUES (?,?,?,?)",
                   (customer["id"], submission or listing, listing, reference))
    return p["expires_at"]
