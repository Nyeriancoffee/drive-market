from __future__ import annotations

import json
import accounts
import allowances
import cloud_store
import shutil
import hashlib
import hmac
import base64
import logging
import mimetypes
import os
import re
import sqlite3
import uuid
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("MARKETPLACE_DATA_DIR", ROOT)).resolve()
UPLOADS = DATA_DIR / "uploads"
DATABASE = DATA_DIR / "marketplace.sqlite3"
DEMO_INVENTORY = ROOT / "demo-listings.json"
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8010"))
MAX_REQUEST = 45 * 1024 * 1024
MAX_PHOTO = 10 * 1024 * 1024
MAX_PHOTOS = 4
MIME_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heic": ".heic", "image/heif": ".heif"}
mimetypes.add_type("image/heic", ".heic")
mimetypes.add_type("image/heif", ".heif")


@contextmanager
def connect_db():
    if cloud_store.enabled():
        with cloud_store.connect() as db:
            yield db
        return
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=DATA_DIR / "server.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if cloud_store.enabled():
        cloud_store.validate()
        with connect_db() as db:
            db.execute("BEGIN IMMEDIATE")
            allowances.initialize(db)
        return
    UPLOADS.mkdir(exist_ok=True)
    with connect_db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS listings (
            id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            year TEXT NOT NULL,
            make TEXT NOT NULL,
            model TEXT NOT NULL,
            trim TEXT NOT NULL,
            body TEXT NOT NULL,
            price INTEGER NOT NULL,
            location TEXT NOT NULL,
            mileage TEXT NOT NULL,
            fuel TEXT NOT NULL,
            transmission TEXT NOT NULL,
            seller_type TEXT NOT NULL,
            seller_name TEXT NOT NULL,
            seller_phone TEXT NOT NULL,
            broker_public INTEGER NOT NULL,
            condition TEXT NOT NULL,
            description TEXT NOT NULL,
            photos TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active'
        )""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(listings)")}
        if "owner_token_hash" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN owner_token_hash TEXT")
        if "seller_email" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN seller_email TEXT")
        if "status" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
        db.execute("""CREATE TABLE IF NOT EXISTS demo_listing_controls (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'active'
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS listing_merchandising (
            id TEXT PRIMARY KEY, availability TEXT NOT NULL DEFAULT 'available',
            promotion TEXT NOT NULL DEFAULT 'none', offer_price INTEGER, offer_end TEXT
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS listing_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id TEXT NOT NULL,
            listing_name TEXT NOT NULL, action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS listing_payments (
            reference TEXT PRIMARY KEY,
            email TEXT NOT NULL,
            seller_type TEXT NOT NULL,
            plan TEXT NOT NULL,
            amount_kes INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            verified_at TEXT,
            consumed_at TEXT
        )""")
        accounts.initialize(db)
        allowances.initialize(db, sqlite=True)


def image_signature_ok(content_type: str, content: bytes) -> bool:
    if content_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/webp":
        return len(content) > 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if content_type in ("image/heic", "image/heif"):
        return len(content) > 12 and content[4:8] == b"ftyp" and content[8:12] in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1")
    return False

def listing_from_row(row):
    photos = json.loads(row["photos"])
    seller_type = row["seller_type"]
    seller_name = row["seller_name"]
    seller_phone = row["seller_phone"]
    if seller_type == "Organization / fleet":
        seller_type = "Organization"
    if seller_type == "Broker / agent" and not row["broker_public"]:
        seller_name = "Private broker profile"
        seller_phone = ""
    return {
        "id": row["id"],
        "mode": row["kind"],
        "expiresAt": row["expires_at"],
        "year": row["year"],
        "make": row["make"],
        "model": row["model"],
        "trim": row["trim"],
        "body": row["body"],
        "price": row["price"],
        "location": row["location"],
        "mileage": row["mileage"],
        "fuel": row["fuel"],
        "transmission": row["transmission"],
        "sellerType": seller_type,
        "sellerName": seller_name,
        "sellerPhone": seller_phone,
        "brokerPublic": bool(row["broker_public"]),
        "verified": False,
        "condition": row["condition"],
        "description": row["description"],
        "photos": photos,
        "img": photos[0] if photos else "",
    }


def merchandising_map():
    with connect_db() as db:
        return {row["id"]: dict(row) for row in db.execute("SELECT * FROM listing_merchandising")}


def apply_merchandising(item, controls, public=False):
    control = controls.get(item["id"], {})
    availability = control.get("availability", "available")
    promotion = control.get("promotion", "none")
    offer_price = control.get("offer_price")
    offer_end = control.get("offer_end")
    if public and offer_end and offer_end < datetime.now(timezone.utc).date().isoformat():
        promotion, offer_price = "none", None
    if public and availability != "available":
        promotion, offer_price = "none", None
    result = {**item, "availability": availability, "promotion": promotion,
              "offerPrice": offer_price, "offerEnd": offer_end}
    if public and promotion != "none" and offer_price is not None:
        result["originalPrice"] = item["price"]
        result["price"] = offer_price
    return result


class PaymentRejected(RuntimeError):
    pass


class MarketplaceHandler(SimpleHTTPRequestHandler):
    server_version = "DriveMarketLocal/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def translate_path(self, path):
        route = urlsplit(path).path
        if re.fullmatch(r"/uploads/[a-f0-9]{32}\.(?:jpg|png|webp|heic|heif)", route):
            return str(UPLOADS / route.rsplit("/", 1)[-1])
        return super().translate_path(path)

    def end_headers(self):
        if urlsplit(self.path).path in ("/", "/index.html", "/app.js", "/accounts.js", "/styles.css"):
            self.send_header("Cache-Control", "no-cache, must-revalidate")
        super().end_headers()

    def do_HEAD(self):
        if urlsplit(self.path).path == "/signup":
            self.path = "/index.html"
        route = urlsplit(self.path).path
        allowed = {"/", "/index.html", "/styles.css", "/app.js", "/admin", "/admin/", "/admin.html", "/admin.css", "/admin.js", "/admin-tools.js", "/accounts.js"}
        if route in ("/admin", "/admin/"):
            self.path = "/admin.html"
        elif route not in allowed and not re.fullmatch(r"/uploads/[a-f0-9]{32}\.(?:jpg|png|webp|heic|heif)", route):
            return self.send_error(404)
        if cloud_store.enabled() and route.startswith("/uploads/"):
            return self.serve_photo(route)
        return super().do_HEAD()

    def send_json(self, status, value, extra_headers=None):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, header in (extra_headers or {}).items():
            self.send_header(name, header)
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def listing_fee(seller_type, plan, payment_method):
        if payment_method.startswith(("usdt-", "usdc-", "bitcoin-")):
            raise ValueError("Crypto checkout is not configured yet. Choose M-Pesa, Airtel Money, card, PesaLink, Apple Pay, or Google Pay.")
        if seller_type == "Private owner":
            fees = {"private-7": 500, "private-30": 1500}
            if plan not in fees:
                raise ValueError("Choose a valid private vehicle listing period.")
            return fees[plan]
        if seller_type in ("Broker / agent", "Dealership", "Organization / fleet", "Organization"):
            fees = {"starter-weekly": 750, "starter-monthly": 2250}
            if plan in ("growth", "pro", "fleet"):
                raise ValueError("This stock capacity needs a confirmed quote before payment.")
            if plan not in fees:
                raise ValueError("Choose a valid broker or dealer plan.")
            return fees[plan]
        raise ValueError("Paid vehicle advertising is only configured for private sellers, brokers, and dealers.")

    def paystack_request(self, endpoint, payload=None):
        secret = os.environ.get("PAYSTACK_SECRET_KEY", "").strip()
        if not secret:
            raise RuntimeError("Online payment is not configured yet. Add PAYSTACK_SECRET_KEY to the Render service environment.")
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            "https://api.paystack.co" + endpoint,
            data=data,
            headers={"Authorization": "Bearer " + secret, "Content-Type": "application/json",
                     "Accept": "application/json", "User-Agent": "DriveMarket/1.0 (+https://drive-market-e-africa.onrender.com/)"},
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            logging.warning("Paystack returned HTTP %s for %s", error.code, endpoint)
            kind = "non-JSON"
            with error:
                try:
                    info = json.loads(error.read(8192))
                    kind = "JSON"
                    if isinstance(info, dict):
                        message = str(info.get("message", "")).lower()
                        code = str(info.get("code", ""))
                        if re.fullmatch(r"[a-z_]{3,48}", code):
                            kind += " " + code
                        for label in ("invalid key", "invalid secret", "ip address", "whitelist",
                                      "not allowed", "permission", "transaction not found", "disabled",
                                      "email", "currency", "phone", "amount", "metadata", "reference",
                                      "mobile money", "channel", "compliance", "business", "activate"):
                            if label in message:
                                kind += " " + label
                                break
                except (ValueError, OSError):
                    pass
            print(f"Paystack {endpoint.split('/')[1]} HTTP {error.code} {kind}", flush=True)
            if error.code in (401, 403):
                raise PaymentRejected("Paystack denied access. Contact support to check the merchant configuration.") from error
            if endpoint == "/charge" and error.code in (400, 422):
                raise PaymentRejected("Paystack rejected the M-Pesa request. Check the payment details or contact support.") from error
            raise RuntimeError("Payment provider could not process the request. Check the Paystack test key and account setup.") from error
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            logging.warning("Paystack request failed for %s: %s", endpoint, error)
            raise RuntimeError("Could not reach the payment provider. Please retry in a moment.") from error

    def read_json_body(self, max_bytes=65536):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > max_bytes:
            return None
        try:
            value = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def require_admin(self):
        username = os.environ.get("ADMIN_USERNAME", "")
        password = os.environ.get("ADMIN_PASSWORD", "")
        if not username or ":" in username or len(password) < 16:
            self.send_json(503, {"error": "Admin access is not configured. Set ADMIN_USERNAME and a 16-character ADMIN_PASSWORD."})
            return False
        authorization = self.headers.get("Authorization", "")
        try:
            scheme, encoded = authorization.split(" ", 1)
            supplied = base64.b64decode(encoded, validate=True).decode("utf-8") if scheme.lower() == "basic" else ""
        except (ValueError, UnicodeDecodeError):
            supplied = ""
        if not hmac.compare_digest(supplied, f"{username}:{password}"):
            self.send_json(401, {"error": "Admin sign in failed. Check your username and password."})
            return False
        return True

    @staticmethod
    def admin_listing_from_row(row):
        listing = listing_from_row(row)
        listing["sellerName"] = row["seller_name"]
        listing["sellerPhone"] = row["seller_phone"]
        listing["sellerEmail"] = row["seller_email"] or ""
        listing["status"] = allowances.status(row)
        listing["createdAt"] = row["created_at"]
        listing["source"] = "seller"
        return apply_merchandising(listing, merchandising_map())

    @staticmethod
    def demo_inventory():
        with DEMO_INVENTORY.open("r", encoding="utf-8") as source:
            return json.load(source)

    @staticmethod
    def admin_demo_listing(item, status):
        return apply_merchandising({**item, "sellerPhone": "", "status": status, "createdAt": "Demo sample", "source": "demo"}, merchandising_map())

    def remove_listing_photos(self, photos):
        upload_root = UPLOADS.resolve()
        for photo in photos:
            if cloud_store.enabled():
                try:
                    with cloud_store.photo_request("DELETE", Path(photo).name):
                        pass
                except (OSError, ValueError):
                    logging.warning("Could not remove stored photo %s", Path(photo).name)
                continue
            image_path = (UPLOADS / Path(photo).name).resolve()
            if image_path.parent == upload_root:
                image_path.unlink(missing_ok=True)

    def do_GET(self):
        if urlsplit(self.path).path == "/signup":
            self.path = "/index.html"
        if self.path == "/api/account/options":
            return self.send_json(200, {"mail": bool(os.getenv("RESEND_API_KEY") and os.getenv("MAIL_FROM"))})
        path = urlsplit(self.path).path
        if path in ("/api/account/me", "/api/account/listings", "/api/account/allowance"):
            customer = accounts.current_customer(self, connect_db)
            if customer is None:
                return self.send_json(401, {"error": "Sign in to your customer account."})
            if path.endswith("/allowance"):
                with connect_db() as db:
                    plan = allowances.current(db, customer)
                    return self.send_json(200, {"remaining": 10-plan["slots_used"], "expiresAt": plan["expires_at"],
                                                "plan": plan["plan"]} if plan else {"remaining": 0})
            if path.endswith("/me"):
                return self.send_json(200, accounts.public_customer(customer))
            with connect_db() as db:
                rows = db.execute("SELECT * FROM listings WHERE customer_id=? ORDER BY created_at DESC", (customer["id"],)).fetchall()
            return self.send_json(200, [{**listing_from_row(row), "status": allowances.status(row)} for row in rows])
        if path == "/api/admin/customers":
            if not self.require_admin():
                return
            with connect_db() as db:
                rows = db.execute("""SELECT c.id,c.name,c.email,c.category,c.organization,c.created_at,c.suspended,
                    (SELECT COUNT(*) FROM listings l WHERE l.customer_id=c.id) AS listing_count
                    FROM customers c ORDER BY c.created_at DESC""").fetchall()
            return self.send_json(200, [dict(row) for row in rows])
        if path == "/api/listing-payments/verify":
            reference = parse_qs(urlsplit(self.path).query).get("reference", [""])[0]
            if not reference or len(reference) > 80:
                return self.send_json(400, {"error": "A valid payment reference is required."})
            with connect_db() as db:
                payment = db.execute("SELECT * FROM listing_payments WHERE reference = ?", (reference,)).fetchone()
            if payment is None:
                return self.send_json(404, {"error": "Payment reference not found."})
            if payment["status"] in ("paid", "used", "failed"):
                state = payment["status"]
                if payment["expires_at"] and payment["expires_at"] <= allowances.now():
                    state = "expired"
                return self.send_json(200, {"status": state, "reference": reference})
            try:
                result = self.paystack_request("/transaction/verify/" + reference)
            except PaymentRejected as error:
                return self.send_json(503, {"error": str(error), "retryable": False})
            except RuntimeError as error:
                return self.send_json(503, {"error": str(error)})
            data = result.get("data", {}) if result.get("status") else {}
            paid = (data.get("status") == "success" and data.get("reference") == reference
                    and data.get("currency") == "KES" and int(data.get("amount", 0)) == payment["amount_kes"] * 100)
            if paid and payment["status"] != "used":
                stamp = allowances.now()
                with connect_db() as db:
                    db.execute("UPDATE listing_payments SET status = 'paid', verified_at = ?, expires_at=? WHERE reference = ? AND status='pending'",
                               (stamp, allowances.end(payment["plan"], stamp), reference))
                return self.send_json(200, {"status": "paid", "reference": reference})
            if data.get("status") in ("failed", "abandoned", "reversed"):
                return self.send_json(200, {"status": "failed", "reference": reference})
            return self.send_json(200, {"status": "pending", "reference": reference})
        if path in ("/admin", "/admin/"):
            self.path = "/admin.html"
            return super().do_GET()
        if path == "/api/admin/transactions":
            if not self.require_admin():
                return
            with connect_db() as db:
                payments = [dict(row) for row in db.execute("SELECT reference, email, seller_type, plan, amount_kes, status, created_at, verified_at, consumed_at FROM listing_payments ORDER BY created_at DESC LIMIT 500")]
                activity = [dict(row) for row in db.execute("SELECT * FROM listing_activity ORDER BY id DESC LIMIT 500")]
            return self.send_json(200, {"payments": payments, "activity": activity})
        if path == "/api/admin/listings":
            if not self.require_admin():
                return
            with connect_db() as db:
                rows = db.execute("SELECT * FROM listings ORDER BY created_at DESC").fetchall()
                controls = {row["id"]: row["status"] for row in db.execute("SELECT id, status FROM demo_listing_controls")}
            seller_listings = [self.admin_listing_from_row(row) for row in rows]
            demo_listings = [self.admin_demo_listing(item, controls.get(item["id"], "active")) for item in self.demo_inventory()]
            return self.send_json(200, seller_listings + demo_listings)
        if path == "/api/demo-listings":
            with connect_db() as db:
                controls = {row["id"]: row["status"] for row in db.execute("SELECT id, status FROM demo_listing_controls")}
            visible = [item for item in self.demo_inventory() if controls.get(item["id"], "active") == "active"]
            merch = merchandising_map()
            return self.send_json(200, [apply_merchandising(item, merch, public=True) for item in visible])
        if path == "/api/listings":
            with connect_db() as db:
                rows = db.execute("SELECT * FROM listings WHERE status = 'active' AND (expires_at IS NULL OR expires_at>?) AND NOT EXISTS (SELECT 1 FROM customers WHERE id=listings.customer_id AND suspended=1) ORDER BY created_at DESC", (allowances.now(),)).fetchall()
            merch = merchandising_map()
            return self.send_json(200, [apply_merchandising(listing_from_row(row), merch, public=True) for row in rows])
        static_paths = {"/", "/index.html", "/styles.css", "/app.js", "/admin.html", "/admin.css", "/admin.js", "/admin-tools.js", "/accounts.js"}
        if path not in static_paths and not re.fullmatch(r"/uploads/[a-f0-9]{32}\.(?:jpg|png|webp|heic|heif)", path):
            return self.send_error(404)
        if cloud_store.enabled() and path.startswith("/uploads/"):
            return self.serve_photo(path)
        return super().do_GET()

    def serve_photo(self, path):
        name = Path(path).name
        try:
            response = cloud_store.photo_request("GET", name)
        except urllib.error.HTTPError as error:
            error.close()
            return self.send_error(404 if error.code in (400, 404) else 502)
        except OSError:
            return self.send_error(502)
        with response:
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(name))
            self.send_header("X-Content-Type-Options", "nosniff")
            if response.headers.get("Content-Length"):
                self.send_header("Content-Length", response.headers["Content-Length"])
            self.end_headers()
            if self.command != "HEAD":
                shutil.copyfileobj(response, self.wfile)

    def do_DELETE(self):
        path_parts = [part for part in urlsplit(self.path).path.split("/") if part]
        if len(path_parts) == 4 and path_parts[:3] == ["api", "admin", "customers"]:
            return accounts.manage(self, path_parts[3], connect_db)
        if len(path_parts) == 4 and path_parts[:3] == ["api", "admin", "listings"]:
            if not self.require_admin():
                return
            listing_id = path_parts[3]
            if any(item["id"] == listing_id for item in self.demo_inventory()):
                return self.send_json(409, {"error": "Demo inventory cannot be permanently deleted. Hide it from the public site instead."})
            with connect_db() as db:
                row = db.execute("SELECT photos FROM listings WHERE id = ?", (listing_id,)).fetchone()
                if row is None:
                    return self.send_json(404, {"error": "Listing not found."})
                photos = json.loads(row["photos"])
                db.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
                db.execute("DELETE FROM listing_merchandising WHERE id = ?", (listing_id,))
            self.remove_listing_photos(photos)
            return self.send_json(200, {"deleted": True, "id": listing_id})
        if len(path_parts) != 3 or path_parts[:2] != ["api", "listings"]:
            return self.send_json(404, {"error": "Listing not found."})
        listing_id = path_parts[2]
        owner_token = self.headers.get("X-Listing-Owner-Token", "")
        customer = accounts.current_customer(self, connect_db)
        token_hash = hashlib.sha256(owner_token.encode("utf-8")).hexdigest()
        with connect_db() as db:
            row = db.execute("SELECT photos, owner_token_hash, customer_id FROM listings WHERE id = ?", (listing_id,)).fetchone()
            if row is None:
                return self.send_json(404, {"error": "Listing not found."})
            stored_hash = row["owner_token_hash"]
            if row["customer_id"]:
                if not customer or customer["id"] != row["customer_id"] or not accounts.same_origin(self):
                    return self.send_json(403, {"error": "Sign in as the listing owner to delete it."})
            elif not owner_token or not stored_hash or not hmac.compare_digest(stored_hash, token_hash):
                return self.send_json(403, {"error": "This device is not authorized to delete this listing."})
            photos = json.loads(row["photos"])
            db.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
            db.execute("DELETE FROM listing_merchandising WHERE id = ?", (listing_id,))
        self.remove_listing_photos(photos)
        return self.send_json(200, {"deleted": True, "id": listing_id})

    def do_PATCH(self):
        path_parts = [part for part in urlsplit(self.path).path.split("/") if part]
        if len(path_parts) == 4 and path_parts[:3] == ["api", "admin", "customers"]:
            return accounts.manage(self, path_parts[3], connect_db)
        if len(path_parts) != 4 or path_parts[:3] != ["api", "admin", "listings"]:
            return self.send_json(404, {"error": "Endpoint not found."})
        if not self.require_admin():
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4096:
                raise ValueError
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return self.send_json(400, {"error": "Send a valid listing status."})
        if not isinstance(payload, dict) or not any(key in payload for key in ("status", "availability", "promotion")):
            return self.send_json(400, {"error": "Provide a visibility, availability or offer setting."})
        status = payload.get("status")
        if status is not None and status not in ("active", "hidden"):
            return self.send_json(400, {"error": "Status must be active or hidden."})
        availability = payload.get("availability")
        promotion = payload.get("promotion")
        if availability is not None and availability not in ("available", "pending", "sold", "out_of_stock"):
            return self.send_json(400, {"error": "Invalid availability."})
        if promotion is not None and promotion not in ("none", "on_offer", "discounted", "holiday"):
            return self.send_json(400, {"error": "Invalid offer type."})
        offer_price = payload.get("offerPrice")
        offer_end = payload.get("offerEnd") or None
        if offer_price is not None and (type(offer_price) is not int or offer_price < 1):
            return self.send_json(400, {"error": "Offer price must be a positive whole amount in KES."})
        if offer_end:
            try:
                if datetime.strptime(offer_end, "%Y-%m-%d").date().isoformat() != offer_end:
                    raise ValueError
            except (ValueError, TypeError):
                return self.send_json(400, {"error": "Enter a valid offer end date."})
        listing_id = path_parts[3]
        demo_item = next((item for item in self.demo_inventory() if item["id"] == listing_id), None)
        with connect_db() as db:
            row = db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone() if not demo_item else None
            if not demo_item and row is None:
                return self.send_json(404, {"error": "Listing not found."})
            price = demo_item["price"] if demo_item else row["price"]
            name = f'{demo_item["make"]} {demo_item["model"]}' if demo_item else f'{row["make"]} {row["model"]}'
            current = db.execute("SELECT * FROM listing_merchandising WHERE id = ?", (listing_id,)).fetchone()
            previous = dict(current) if current else {"availability": "available", "promotion": "none", "offer_price": None, "offer_end": None}
            new_availability = availability or previous["availability"]
            new_promotion = promotion or previous["promotion"]
            new_price = offer_price if promotion is not None else previous["offer_price"]
            new_end = offer_end if promotion is not None else previous["offer_end"]
            if new_promotion == "none":
                new_price, new_end = None, None
            if new_promotion == "discounted" and new_price is None:
                return self.send_json(400, {"error": "Enter a discounted price below the asking price."})
            if new_price is not None and new_price >= price:
                return self.send_json(400, {"error": "Offer price must be below the asking price."})
            if status == "active" and row and allowances.status(row) == "expired":
                return self.send_json(409, {"error": "This advertising period has expired."})
            if status is not None:
                if demo_item:
                    db.execute("INSERT INTO demo_listing_controls (id, status) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET status = excluded.status", (listing_id, status))
                else:
                    db.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))
            if availability is not None or promotion is not None:
                db.execute("INSERT INTO listing_merchandising (id, availability, promotion, offer_price, offer_end) VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET availability=excluded.availability, promotion=excluded.promotion, offer_price=excluded.offer_price, offer_end=excluded.offer_end",
                           (listing_id, new_availability, new_promotion, new_price, new_end))
                if (new_availability, new_promotion, new_price, new_end) != (previous["availability"], previous["promotion"], previous["offer_price"], previous["offer_end"]):
                    details = json.dumps({"from": previous["availability"], "availability": new_availability, "promotion": new_promotion, "offer_price": new_price, "offer_end": new_end})
                    db.execute("INSERT INTO listing_activity (listing_id, listing_name, action, details, created_at) VALUES (?, ?, ?, ?, ?)",
                               (listing_id, name, "availability" if new_availability != previous["availability"] else "offer", details, datetime.now(timezone.utc).isoformat()))
            if demo_item:
                control = db.execute("SELECT status FROM demo_listing_controls WHERE id = ?", (listing_id,)).fetchone()
                final_status = control["status"] if control else "active"
            else:
                row = db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        return self.send_json(200, self.admin_demo_listing(demo_item, final_status) if demo_item else self.admin_listing_from_row(row))

    def do_POST(self):
        path = urlsplit(self.path).path
        if path.startswith("/api/account/"):
            return accounts.handle_post(self, path, connect_db)
        customer = accounts.current_customer(self, connect_db)
        if customer and not accounts.same_origin(self):
            return self.send_json(403, {"error": "Cross-origin requests are not allowed."})
        if path == "/api/listing-payments/initialize":
            payload = self.read_json_body()
            if payload is None:
                return self.send_json(400, {"error": "Send valid payment details."})
            if payload.get("account_required") and not customer:
                return self.send_json(401, {"error": "Sign in again before starting payment."})
            email = str(payload.get("email", "")).strip().lower()
            if email.endswith("@example.test") and not os.getenv("PAYSTACK_SECRET_KEY", "").strip().startswith("sk_test_"):
                return self.send_json(403, {"error": "Test accounts require Paystack test mode."})
            if len(email) > 254 or "@" not in email or "." not in email.rsplit("@", 1)[-1]:
                return self.send_json(400, {"error": "Enter a valid email address for your payment receipt."})
            seller_type = str(payload.get("seller_type", ""))
            if customer and (customer["category"] == "Buyer" or customer["category"] != seller_type or customer["email"] != email):
                return self.send_json(403, {"error": "Payment details must match your seller account category and email."})
            plan = str(payload.get("plan", ""))
            payment_method = str(payload.get("payment_method", ""))
            try:
                amount_kes = self.listing_fee(seller_type, plan, payment_method)
            except ValueError as error:
                return self.send_json(400, {"error": str(error)})
            if plan in allowances.STARTER:
                if not customer:
                    return self.send_json(401, {"error": "Sign in to use a 10-car Starter plan."})
                with connect_db() as db:
                    if allowances.current(db, customer):
                        return self.send_json(409, {"error": "An active allowance is available. Reopen the listing form to use it."})
            if payment_method == "M-Pesa":
                phone = re.sub(r"[\s()\-]", "", str(payload.get("phone", "")))
                match = re.fullmatch(r"(?:\+?254|0)([17]\d{8})", phone)
                if not match:
                    return self.send_json(400, {"error": "Enter a valid Kenyan M-Pesa number, such as 0712345678."})
                secret = os.environ.get("PAYSTACK_SECRET_KEY", "").strip()
                if not secret:
                    return self.send_json(503, {"error": "Paystack is not configured on the server."})
                request_id = str(payload.get("request_id", ""))
                if not re.fullmatch(r"[a-f0-9]{32}", request_id):
                    return self.send_json(400, {"error": "A valid payment request ID is required."})
                reference = "dm-" + request_id
                with connect_db() as db:
                    inserted = db.execute("INSERT INTO listing_payments (reference, email, seller_type, plan, amount_kes, created_at, customer_id) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(reference) DO NOTHING",
                                          (reference, email, seller_type, plan, amount_kes, allowances.now(), customer["id"] if customer else None)).rowcount
                    existing = db.execute("SELECT * FROM listing_payments WHERE reference = ?", (reference,)).fetchone()
                    if existing["customer_id"] != (customer["id"] if customer else None) or (existing["email"], existing["seller_type"], existing["plan"]) != (email, seller_type, plan):
                        return self.send_json(409, {"error": "This payment request belongs to different listing details."})
                if not inserted and existing["status"] == "failed":
                    return self.send_json(409, {"error": "Previous request rejected. Start a new payment.", "status": "failed"})
                if not inserted:
                    return self.send_json(200, {"reference": reference, "amount_kes": amount_kes, "test_mode": secret.startswith("sk_test_"), "status": "pending"})
                try:
                    receipt = email
                    if email.endswith("@example.test") and secret.startswith("sk_test_"):
                        receipt = "qa-" + request_id + "@example.com"
                    result = self.paystack_request("/charge", {
                        "email": receipt, "amount": amount_kes * 100, "currency": "KES", "reference": reference,
                        "mobile_money": {"phone": "+254" + match.group(1), "provider": "mpesa"},
                        "metadata": {"purpose": "Drive Market vehicle listing fee", "plan": plan, "seller_type": seller_type},
                    })
                    if not result.get("status"):
                        return self.send_json(502, {"error": "Paystack could not start the M-Pesa request. Check your Paystack account before retrying."})
                except PaymentRejected as error:
                    with connect_db() as db:
                        db.execute("UPDATE listing_payments SET status='failed' WHERE reference=? AND status='pending'", (reference,))
                    return self.send_json(502, {"error": str(error), "status": "failed"})
                except RuntimeError:
                    # A timeout can occur after the provider accepted the charge. Keep the reference for verification.
                    return self.send_json(202, {"reference": reference, "amount_kes": amount_kes, "test_mode": secret.startswith("sk_test_"), "status": "pending"})
                return self.send_json(201, {"reference": reference, "amount_kes": amount_kes, "test_mode": secret.startswith("sk_test_"), "status": "pending"})
            reference = "dm-" + uuid.uuid4().hex
            host = self.headers.get("Host", "drive-market-e-africa.onrender.com")
            scheme = "https" if self.headers.get("X-Forwarded-Proto", "https") == "https" else "http"
            try:
                result = self.paystack_request("/transaction/initialize", {
                    "email": email,
                    "amount": str(amount_kes * 100),
                    "currency": "KES",
                    "reference": reference,
                    "callback_url": f"{scheme}://{host}/",
                    "metadata": {"purpose": "Drive Market vehicle listing fee", "plan": plan,
                                 "seller_type": seller_type, "preferred_payment_method": payment_method},
                })
            except RuntimeError as error:
                return self.send_json(503, {"error": str(error)})
            if not result.get("status") or not result.get("data", {}).get("authorization_url"):
                return self.send_json(502, {"error": "The payment provider did not return a checkout link."})
            with connect_db() as db:
                db.execute("INSERT INTO listing_payments (reference, email, seller_type, plan, amount_kes, created_at, customer_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (reference, email, seller_type, plan, amount_kes, allowances.now(), customer["id"] if customer else None))
            return self.send_json(201, {"reference": reference, "authorization_url": result["data"]["authorization_url"],
                                        "amount_kes": amount_kes})

        if path != "/api/listings":
            return self.send_json(404, {"error": "Endpoint not found."})

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "Invalid content length."})
        if length <= 0 or length > MAX_REQUEST:
            return self.send_json(413, {"error": "Upload is empty or exceeds the 45 MB request limit."})

        content_type = self.headers.get("Content-Type", "")
        if not content_type.lower().startswith("multipart/form-data;"):
            return self.send_json(415, {"error": "Send listing details and photos as a multipart form."})

        raw = self.rfile.read(length)
        message = BytesParser(policy=policy.default).parsebytes(
            f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw
        )
        if not message.is_multipart():
            return self.send_json(400, {"error": "Could not read the upload form."})

        fields = {}
        uploads = []
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            content = part.get_payload(decode=True) or b""
            if name == "images" and filename:
                image_type = part.get_content_type().lower()
                extension = Path(filename).suffix.lower()
                if extension == ".heic":
                    image_type = "image/heic"
                elif extension == ".heif":
                    image_type = "image/heif"
                uploads.append((image_type, content))
            elif name:
                charset = part.get_content_charset() or "utf-8"
                fields[name] = content.decode(charset, errors="replace").strip()

        required = ("kind", "year", "make", "model", "price", "location", "condition", "description", "seller_type", "seller_name", "seller_phone")
        missing = [name for name in required if not fields.get(name)]
        if missing:
            return self.send_json(400, {"error": "Missing required fields: " + ", ".join(missing)})
        if fields["kind"] not in ("cars", "parts"):
            return self.send_json(400, {"error": "Choose a car or spare-part listing."})
        if fields.get("account_required") == "true" and not customer:
            return self.send_json(401, {"error": "Sign in again before publishing."})
        if fields["seller_type"] not in (*accounts.ROLES[1:], "Organization"):
            return self.send_json(400, {"error": "Choose a valid seller category."})
        if customer and (customer["category"] == "Buyer" or customer["category"] != fields["seller_type"]):
            return self.send_json(403, {"error": "Your account category does not permit this listing."})
        seller_email = fields.get("seller_email", "").strip().lower()
        if customer and customer["email"] != seller_email:
            return self.send_json(403, {"error": "Use the email associated with your account."})
        if seller_email and (len(seller_email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", seller_email)):
            return self.send_json(400, {"error": "Enter a valid seller contact email."})
        payment_reference = ""
        submission = fields.get("submission_id", "")
        if submission and not re.fullmatch("[a-f0-9]{32}", submission):
            return self.send_json(400, {"error": "Invalid submission ID."})
        def previous(db):
            if customer and submission:
                return db.execute("""SELECT s.listing_id,l.* FROM vehicle_submissions s LEFT JOIN listings l
                                  ON l.id=s.listing_id WHERE s.customer_id=? AND s.submission_id=?""",
                                  (customer["id"], submission)).fetchone()

        if fields["kind"] == "cars":
            payment_reference = fields.get("payment_reference", "")
            with connect_db() as db:
                prior = previous(db)
                if prior:
                    if not prior["id"]:
                        return self.send_json(409, {"error": "This submission was deleted."})
                    return self.send_json(200, {**listing_from_row(prior), "status": allowances.status(prior)})
                if fields.get("use_allowance") == "true":
                    payment = allowances.current(db, customer)
                    if not payment:
                        return self.send_json(409, {"error": "No slots remain or the plan expired. Reopen the form."})
                    payment_reference = payment["reference"]
                else:
                    payment = db.execute("SELECT * FROM listing_payments WHERE reference=?", (payment_reference,)).fetchone()
                    if not payment or payment["status"] != "paid":
                        return self.send_json(402, {"error": "A verified, unused payment or an active allowance is required."})
                if payment["seller_type"] != fields["seller_type"] or payment["email"] != seller_email or (
                        payment["customer_id"] and (not customer or payment["customer_id"] != customer["id"])):
                    return self.send_json(403, {"error": "Payment does not match this seller."})
                if not payment["expires_at"] or payment["expires_at"] <= allowances.now():
                    return self.send_json(409, {"error": "This payment period expired."})
        owner_token = fields.get("owner_token", "")
        if owner_token and len(owner_token) < 32:
            return self.send_json(400, {"error": "Invalid listing owner key."})
        owner_token_hash = hashlib.sha256(owner_token.encode("utf-8")).hexdigest() if owner_token else None
        try:
            price = int(fields["price"])
            if price < 1:
                raise ValueError
        except ValueError:
            return self.send_json(400, {"error": "Enter a valid price in KES."})
        if len(uploads) < 1 or len(uploads) > MAX_PHOTOS:
            return self.send_json(400, {"error": "Add between 1 and 4 listing photos."})

        for image_type, content in uploads:
            if not content or len(content) > MAX_PHOTO:
                return self.send_json(413, {"error": "Each photo must be smaller than 10 MB."})
            if image_type not in MIME_EXTENSIONS or not image_signature_ok(image_type, content):
                return self.send_json(415, {"error": "Use valid JPG, PNG, WebP, HEIC, or HEIF image files."})

        stored_names = []
        listing_id = "srv-" + uuid.uuid4().hex[:14]
        try:
            for image_type, content in uploads:
                stored_name = f"{uuid.uuid4().hex}{MIME_EXTENSIONS[image_type]}"
                if cloud_store.enabled():
                    with cloud_store.photo_request("POST", stored_name, content, image_type):
                        pass
                else:
                    (UPLOADS / stored_name).write_bytes(content)
                stored_names.append("/uploads/" + stored_name)

            now = datetime.now(timezone.utc).isoformat()
            role = fields["seller_type"]
            kind = fields["kind"]
            body = fields.get("category", "") if kind == "parts" else fields.get("body", "")
            trim = fields.get("name", "") if kind == "parts" else fields.get("model", "")
            mileage = ("Fits " + fields["year"]) if kind == "parts" else ((fields.get("mileage", "") + " km") if fields.get("mileage") else "Mileage not provided")
            fuel = fields["condition"] if kind == "parts" else fields.get("fuel", "Petrol")
            transmission = "New" if kind == "parts" else fields.get("transmission", "Automatic")

            with connect_db() as db:
                db.execute("BEGIN IMMEDIATE")
                if customer and not db.execute("SELECT 1 FROM customers WHERE id=? AND category=? AND suspended=0",
                                               (customer["id"], customer["category"])).fetchone():
                    raise RuntimeError("Account changed. Please sign in again.")
                expiry = None
                if payment_reference:
                    if previous(db):
                        raise allowances.Unavailable()
                    expiry = allowances.reserve(db, payment_reference, customer, role, seller_email,
                                                listing_id, submission, now)
                db.execute("""INSERT INTO listings (
                    id, kind, year, make, model, trim, body, price, location, mileage,
                    fuel, transmission, seller_type, seller_name, seller_phone,
                    broker_public, condition, description, photos, created_at, owner_token_hash, seller_email, customer_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (listing_id, kind, fields["year"], fields["make"], fields["model"], trim,
                     body, price, fields["location"], mileage, fuel, transmission, role,
                     fields["seller_name"], fields["seller_phone"],
                     1 if fields.get("broker_public", "true").lower() == "true" else 0,
                     fields["condition"], fields["description"], json.dumps(stored_names), now, None if customer else owner_token_hash, seller_email, customer["id"] if customer else None))
                if expiry:
                    db.execute("UPDATE listings SET expires_at=? WHERE id=?", (expiry, listing_id))
                if seller_email.endswith("@example.test"):
                    db.execute("UPDATE listings SET status='hidden' WHERE id=?", (listing_id,))
                row = db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
                result = {**listing_from_row(row), "status": row["status"]}
        except allowances.Unavailable:
            self.remove_listing_photos(stored_names)
            with connect_db() as db:
                prior = previous(db)
                if prior and prior["id"]:
                    return self.send_json(200, {**listing_from_row(prior), "status": allowances.status(prior)})
            return self.send_json(409, {"error": "The payment or slot is no longer available. Reopen the form."})
        except Exception as error:
            logging.exception("Could not save marketplace listing %s", listing_id)
            self.remove_listing_photos(stored_names)
            return self.send_json(500, {"error": "Could not save the listing. Contact support before retrying payment."})
        return self.send_json(201, result)

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {self.address_string()} {format % args}")


if __name__ == "__main__":
    initialize()
    server = ThreadingHTTPServer((HOST, PORT), MarketplaceHandler)
    print(f"Drive Market is running at http://{HOST}:{PORT}")
    print("Local prototype server only. Do not expose this development server to the public internet.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping Drive Market.")
    finally:
        server.server_close()








