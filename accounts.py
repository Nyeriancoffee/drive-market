"""Customer authentication and account data for Drive Market."""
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
                            WHERE s.token_hash=? AND s.expires>?""", (digest(token), int(time.time()))).fetchone()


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
                          ON CONFLICT(bucket) DO UPDATE SET count=count+1""", (bucket, now + 900))
            count = db.execute("SELECT count FROM customer_attempts WHERE bucket=?", (bucket,)).fetchone()[0]
            allowed = allowed and count <= limit
        return allowed


def handle_post(handler, path, connect_db):
    if not same_origin(handler):
        return handler.send_json(403, {"error": "Cross-origin account requests are not allowed."})
    if path == "/api/account/logout":
        token = session_token(handler)
        if token:
            with connect_db() as db:
                db.execute("DELETE FROM customer_sessions WHERE token_hash=?", (digest(token),))
        return handler.send_json(200, {"signed_out": True}, {"Set-Cookie": cookie_header(handler)})
    if path not in ("/api/account/register", "/api/account/login"):
        return handler.send_json(404, {"error": "Account endpoint not found."})
    if handler.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
        return handler.send_json(415, {"error": "Send JSON account details."})
    data = handler.read_json_body(8192)
    if not data or not isinstance(data.get("email"), str) or not isinstance(data.get("password"), str):
        return handler.send_json(400, {"error": "Enter an email and password."})
    email = data["email"].strip().lower()
    password = data["password"]
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or not 1 <= len(password) <= 128:
        return handler.send_json(400, {"error": "Enter a valid email and password."})
    if not attempt_allowed(connect_db, email, handler.client_address[0]):
        return handler.send_json(429, {"error": "Too many attempts. Wait 15 minutes before retrying."})
    if path.endswith("/register"):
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
        account_id = secrets.token_hex(16)
        hashed = password_hash(password)
        try:
            with connect_db() as db:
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
        db.execute("DELETE FROM customer_sessions WHERE expires<=?", (now,))
        old = session_token(handler)
        if old:
            db.execute("DELETE FROM customer_sessions WHERE token_hash=?", (digest(old),))
        db.execute("INSERT INTO customer_sessions VALUES (?,?,?)", (digest(token), row["id"], now + SESSION_SECONDS))
    return handler.send_json(status, public_customer(row), {"Set-Cookie": cookie_header(handler, token, SESSION_SECONDS)})
