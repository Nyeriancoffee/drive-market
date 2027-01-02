"""Customer authentication and account data for Drive Market."""
import json
import urllib.request
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from http.cookies import SimpleCookie, CookieError
from urllib.parse import urlsplit

ROLES = ("Buyer", "Private owner", "Broker / agent", "Dealership", "Organization / fleet", "Parts seller")
SESSION_SECONDS = 7 * 86400
ITERATIONS = 600_000
COOKIE = "dm_customer"
DUMMY_SALT = bytes(16)


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS recovery_keys (
        customer_id TEXT PRIMARY KEY, digest TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS email_codes (
        email TEXT PRIMARY KEY, purpose TEXT, digest TEXT, expires INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS customers (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
        category TEXT NOT NULL, organization TEXT NOT NULL, password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS customer_sessions (
        token_hash TEXT PRIMARY KEY, customer_id TEXT NOT NULL, expires INTEGER NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS customer_sessions_expiry ON customer_sessions(expires)")
    db.execute("""CREATE TABLE IF NOT EXISTS customer_attempts (
        bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, expires INTEGER NOT NULL
    )""")
    if "suspended" not in {row[1] for row in db.execute("PRAGMA table_info(customers)")}:
        db.execute("ALTER TABLE customers ADD COLUMN suspended INTEGER NOT NULL DEFAULT 0")
    if "customer_id" not in {row[1] for row in db.execute("PRAGMA table_info(listings)")}:
        db.execute("ALTER TABLE listings ADD COLUMN customer_id TEXT")
    db.execute("CREATE INDEX IF NOT EXISTS listings_customer ON listings(customer_id)")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def password_hash(password, salt=None):
    salt = secrets.token_bytes(16) if salt is None else salt
    hashed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return salt.hex() + ":" + hashed.hex()


def valid_password(password, stored):
    salt = bytes.fromhex(stored.split(":")[0]) if stored else DUMMY_SALT
    calculated = password_hash(password, salt)
    return bool(stored) and hmac.compare_digest(calculated, stored)


def public_customer(row):
    return {key: row[key] for key in ("id", "name", "email", "category", "organization", "created_at")}


def session_token(handler):
    try:
        cookie = SimpleCookie(handler.headers.get("Cookie", ""))
        token = cookie[COOKIE].value if COOKIE in cookie else ""
        return token if re.fullmatch(r"[A-Za-z0-9_-]{43}", token) else ""
    except CookieError:
        return ""


def current_customer(handler, connect_db):
    token = session_token(handler)
    if not token:
        return None
    with connect_db() as db:
        return db.execute("""SELECT c.* FROM customers c JOIN customer_sessions s ON c.id=s.customer_id
                            WHERE c.suspended=0 AND s.token_hash=? AND s.expires>?""", (digest(token), int(time.time()))).fetchone()


def cookie_header(handler, token="", expires=0):
    # HTTPS is required except for local development. RENDER is set by the platform.
    host = handler.headers.get("Host", "").lower()
    local = re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?", host)
    secure = "; Secure" if os.environ.get("RENDER") or not local else ""
    return f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={expires}{secure}"


def same_origin(handler):
    origin = handler.headers.get("Origin")
    if not origin:
        return True  # non-browser clients; cookies are SameSite=Strict
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and parsed.netloc.lower() == handler.headers.get("Host", "").lower()


def attempt_allowed(connect_db, email, peer):
    now = int(time.time())
    with connect_db() as db:
        db.execute("DELETE FROM customer_attempts WHERE expires<=?", (now,))
        allowed = True
        for bucket, limit in (("email:" + digest(email), 10), ("peer:" + digest(peer), 100)):
            db.execute("""INSERT INTO customer_attempts VALUES (?,1,?)
                          ON CONFLICT(bucket) DO UPDATE SET count=customer_attempts.count+1""", (bucket, now + 900))
            count = db.execute("SELECT count FROM customer_attempts WHERE bucket=?", (bucket,)).fetchone()["count"]
            allowed = allowed and count <= limit
        return allowed


def send_code(email, code):
    payload = {"from": os.environ["MAIL_FROM"], "to": [email],
               "subject": "Drive Market verification code",
               "text": f"Your Drive Market code is {code}. It expires in 10 minutes. Never share this code."}
    request = urllib.request.Request("https://api.resend.com/emails", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["RESEND_API_KEY"]})
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def valid_code(db, email, purpose, code):
    return db.execute("DELETE FROM email_codes WHERE email=? AND purpose=? AND digest=? AND expires>?",
                      (email, purpose, digest(code), time.time())).rowcount == 1


def handle_post(handler, path, connect_db):
    if not same_origin(handler):
        return handler.send_json(403, {"error": "Cross-origin account requests are not allowed."})
    if path == "/api/account/logout":
        token = session_token(handler)
        if token:
            with connect_db() as db:
                db.execute("DELETE FROM customer_sessions WHERE token_hash=?", (digest(token),))
        return handler.send_json(200, {"signed_out": True}, {"Set-Cookie": cookie_header(handler)})
    if path not in ("/api/account/register", "/api/account/login", "/api/account/reset", "/api/account/code"):
        return handler.send_json(404, {"error": "Account endpoint not found."})
    if handler.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
        return handler.send_json(415, {"error": "Send JSON account details."})
    data = handler.read_json_body(8192)
    if path.endswith("/code") and data:
        data["password"] = "unused"
    if not data or not isinstance(data.get("email"), str) or not isinstance(data.get("password"), str):
        return handler.send_json(400, {"error": "Enter an email and password."})
    email = data["email"].strip().lower()
    password = data["password"]
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or not 1 <= len(password) <= 128:
        return handler.send_json(400, {"error": "Enter a valid email and password."})
    if not attempt_allowed(connect_db, email, handler.client_address[0]):
        return handler.send_json(429, {"error": "Too many attempts. Wait 15 minutes before retrying."})
    enabled = bool(os.getenv("RESEND_API_KEY") and os.getenv("MAIL_FROM"))
    code = str(data.get("code", "")).strip()
    recovery = None
    if path.endswith("/code"):
        purpose = data.get("purpose")
        if not enabled:
            return handler.send_json(503, {"error": "Email delivery is unavailable. Use your saved recovery code."})
        if purpose not in ("register", "reset"):
            return handler.send_json(400, {"error": "Invalid request."})
        code = secrets.token_hex(5)
        try:
            send_code(email, code)
        except (OSError, ValueError):
            return handler.send_json(503, {"error": "Could not send email. Try again later."})
        with connect_db() as db:
            db.execute("DELETE FROM email_codes WHERE expires<=?", (time.time(),))
            db.execute("INSERT INTO email_codes VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET purpose=excluded.purpose,digest=excluded.digest,expires=excluded.expires",
                       (email, purpose, digest(code), int(time.time())+600))
        return handler.send_json(200, {"sent": True})
    if path.endswith("/reset"):
        if len(password)<12:
            return handler.send_json(400, {"error": "Use at least 12 characters."})
        with connect_db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM customers WHERE email=?", (email,)).fetchone()
            if not row or row["suspended"] or not (valid_code(db,email,"reset",code) or db.execute(
                    "DELETE FROM recovery_keys WHERE customer_id=? AND digest=?", (row["id"],digest(code))).rowcount):
                return handler.send_json(400, {"error": "Invalid or expired recovery code."})
            recovery = secrets.token_urlsafe(24)
            db.execute("UPDATE customers SET password_hash=? WHERE id=?", (password_hash(password),row["id"]))
            row = db.execute("SELECT * FROM customers WHERE email=?", (email,)).fetchone()
            db.execute("DELETE FROM customer_sessions WHERE customer_id=?", (row["id"],))
            db.execute("DELETE FROM email_codes WHERE email=?", (email,))
            db.execute("INSERT INTO recovery_keys VALUES (?,?) ON CONFLICT(customer_id) DO UPDATE SET digest=excluded.digest", (row["id"],digest(recovery)))
        status = 200
    elif path.endswith("/register"):
        name = data.get("name", "")
        organization = data.get("organization", "")
        category = data.get("category", "")
        if not isinstance(name, str) or not isinstance(organization, str) or category not in ROLES:
            return handler.send_json(400, {"error": "Choose a valid customer category and name."})
        name, organization = name.strip(), organization.strip()
        if not 2 <= len(name) <= 100 or len(organization) > 160 or not 12 <= len(password) <= 128:
            return handler.send_json(400, {"error": "Enter a name and a password of at least 12 characters."})
        if category in ("Dealership", "Organization / fleet", "Parts seller") and not organization:
            return handler.send_json(400, {"error": "Enter the business or organization name."})
        if enabled and not code:
            return handler.send_json(400, {"error":"Request a verification code and enter it below."})
        recovery = secrets.token_urlsafe(24)
        account_id = secrets.token_hex(16)
        hashed = password_hash(password)
        try:
            with connect_db() as db:
                if enabled and not valid_code(db,email,"register",code):
                    return handler.send_json(400, {"error":"Invalid or expired email code."})
                db.execute("INSERT INTO recovery_keys VALUES (?,?)",(account_id,digest(recovery)))
                db.execute("INSERT INTO customers(id,name,email,category,organization,password_hash) VALUES(?,?,?,?,?,?)",
                           (account_id, name, email, category, organization, hashed))
                row = db.execute("SELECT * FROM customers WHERE id=?", (account_id,)).fetchone()
        except sqlite3.IntegrityError:
            return handler.send_json(409, {"error": "Unable to register this email. Try signing in."})
        status = 201
    else:
        with connect_db() as db:
            row = db.execute("SELECT * FROM customers WHERE email=?", (email,)).fetchone()
        if not valid_password(password, row["password_hash"] if row else None):
            return handler.send_json(401, {"error": "Incorrect email or password."})
        status = 200
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with connect_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM customers WHERE id=? AND suspended=0 AND password_hash=?",
                          (row["id"], row["password_hash"])).fetchone():
            return handler.send_json(403, {"error": "Account unavailable. Contact support."})
        db.execute("DELETE FROM customer_sessions WHERE expires<=?", (now,))
        old = session_token(handler)
        if old:
            db.execute("DELETE FROM customer_sessions WHERE token_hash=?", (digest(old),))
        db.execute("INSERT INTO customer_sessions VALUES (?,?,?)", (digest(token), row["id"], now + SESSION_SECONDS))
    result = public_customer(row)
    if recovery:
        result["recovery"] = recovery
    return handler.send_json(status, result, {"Set-Cookie": cookie_header(handler, token, SESSION_SECONDS)})


def manage(handler, customer_id, connect_db):
    if not handler.require_admin():
        return
    if not same_origin(handler):
        return handler.send_json(403, {"error": "Cross-origin requests are not allowed."})
    data = handler.read_json_body(4096) or {}
    action = data.get("action")
    with connect_db() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if not row:
            return handler.send_json(404, {"error": "Customer no longer exists."})
        owns = db.execute("SELECT 1 FROM listings WHERE customer_id=? LIMIT 1", (customer_id,)).fetchone()
        if handler.command == "DELETE":
            if data.get("confirm") != row["email"]:
                return handler.send_json(400, {"error": "Enter the account email to confirm."})
            if owns:
                return handler.send_json(409, {"error": "This account still owns listings. Suspend it instead."})
            db.execute("DELETE FROM recovery_keys WHERE customer_id=?", (customer_id,))
            db.execute("DELETE FROM email_codes WHERE email=?", (row["email"],))
            db.execute("DELETE FROM customers WHERE id=?", (customer_id,))
        elif action == "edit":
            name, org, role = (data.get(k) for k in ("name", "organization", "category"))
            if not isinstance(name, str) or not isinstance(org, str) or role not in ROLES:
                return handler.send_json(400, {"error": "Invalid profile."})
            name, org = name.strip(), org.strip()
            if not 2 <= len(name) <= 100 or len(org) > 160:
                return handler.send_json(400, {"error": "Check the name and organization lengths."})
            if role in ("Dealership", "Organization / fleet", "Parts seller") and not org:
                return handler.send_json(400, {"error": "Enter a business name."})
            if owns and role != row["category"]:
                return handler.send_json(409, {"error": "Category cannot change while this customer owns listings."})
            db.execute("UPDATE customers SET name=?, organization=?, category=? WHERE id=?",
                       (name, org, role, customer_id))
        elif action in ("suspend", "reactivate"):
            db.execute("UPDATE customers SET suspended=? WHERE id=?", (int(action == "suspend"), customer_id))
        else:
            return handler.send_json(400, {"error": "Unknown customer action."})
        if handler.command == "DELETE" or action == "suspend" or (action == "edit" and role != row["category"]):
            db.execute("DELETE FROM customer_sessions WHERE customer_id=?", (customer_id,))
    return handler.send_json(200, {"ok": True})
