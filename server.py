from __future__ import annotations

import json
import hashlib
import hmac
import base64
import logging
import mimetypes
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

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


def connect_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=DATA_DIR / "server.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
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
        if "status" not in columns:
            db.execute("ALTER TABLE listings ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
        db.execute("""CREATE TABLE IF NOT EXISTS demo_listing_controls (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'active'
        )""")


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


class MarketplaceHandler(SimpleHTTPRequestHandler):
    server_version = "DriveMarketLocal/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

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
        listing["sellerPhone"] = row["seller_phone"]
        listing["status"] = row["status"]
        listing["createdAt"] = row["created_at"]
        listing["source"] = "seller"
        return listing

    @staticmethod
    def demo_inventory():
        with DEMO_INVENTORY.open("r", encoding="utf-8") as source:
            return json.load(source)

    @staticmethod
    def admin_demo_listing(item, status):
        return {**item, "sellerPhone": "", "status": status, "createdAt": "Demo sample", "source": "demo"}

    def remove_listing_photos(self, photos):
        upload_root = UPLOADS.resolve()
        for photo in photos:
            image_path = (UPLOADS / Path(photo).name).resolve()
            if image_path.parent == upload_root:
                image_path.unlink(missing_ok=True)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ("/admin", "/admin/"):
            self.path = "/admin.html"
            return super().do_GET()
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
            return self.send_json(200, visible)
        if path == "/api/listings":
            with connect_db() as db:
                rows = db.execute("SELECT * FROM listings WHERE status = 'active' ORDER BY created_at DESC").fetchall()
            return self.send_json(200, [listing_from_row(row) for row in rows])
        return super().do_GET()

    def do_DELETE(self):
        path_parts = [part for part in urlsplit(self.path).path.split("/") if part]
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
            self.remove_listing_photos(photos)
            return self.send_json(200, {"deleted": True, "id": listing_id})
        if len(path_parts) != 3 or path_parts[:2] != ["api", "listings"]:
            return self.send_json(404, {"error": "Listing not found."})
        listing_id = path_parts[2]
        owner_token = self.headers.get("X-Listing-Owner-Token", "")
        if not owner_token:
            return self.send_json(401, {"error": "This device does not have the listing owner key."})
        token_hash = hashlib.sha256(owner_token.encode("utf-8")).hexdigest()
        with connect_db() as db:
            row = db.execute("SELECT photos, owner_token_hash FROM listings WHERE id = ?", (listing_id,)).fetchone()
            if row is None:
                return self.send_json(404, {"error": "Listing not found."})
            stored_hash = row["owner_token_hash"]
            if not stored_hash or not hmac.compare_digest(stored_hash, token_hash):
                return self.send_json(403, {"error": "This device is not authorized to delete this listing."})
            photos = json.loads(row["photos"])
            db.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
        self.remove_listing_photos(photos)
        return self.send_json(200, {"deleted": True, "id": listing_id})

    def do_PATCH(self):
        path_parts = [part for part in urlsplit(self.path).path.split("/") if part]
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
        status = payload.get("status") if isinstance(payload, dict) else None
        if status not in ("active", "hidden"):
            return self.send_json(400, {"error": "Status must be active or hidden."})
        listing_id = path_parts[3]
        demo_item = next((item for item in self.demo_inventory() if item["id"] == listing_id), None)
        if demo_item:
            with connect_db() as db:
                db.execute("INSERT INTO demo_listing_controls (id, status) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET status = excluded.status", (listing_id, status))
            return self.send_json(200, self.admin_demo_listing(demo_item, status))
        with connect_db() as db:
            cursor = db.execute("UPDATE listings SET status = ? WHERE id = ?", (status, listing_id))
            if cursor.rowcount == 0:
                return self.send_json(404, {"error": "Listing not found."})
            row = db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        return self.send_json(200, self.admin_listing_from_row(row))

    def do_POST(self):
        if urlsplit(self.path).path != "/api/listings":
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
                db.execute("""INSERT INTO listings (
                    id, kind, year, make, model, trim, body, price, location, mileage,
                    fuel, transmission, seller_type, seller_name, seller_phone,
                    broker_public, condition, description, photos, created_at, owner_token_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (listing_id, kind, fields["year"], fields["make"], fields["model"], trim,
                     body, price, fields["location"], mileage, fuel, transmission, role,
                     fields["seller_name"], fields["seller_phone"],
                     1 if fields.get("broker_public", "true").lower() == "true" else 0,
                     fields["condition"], fields["description"], json.dumps(stored_names), now, owner_token_hash))
                row = db.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
            return self.send_json(201, listing_from_row(row))
        except Exception as error:
            logging.exception("Could not save marketplace listing %s", listing_id)
            for name in stored_names:
                (ROOT / name.lstrip("/")).unlink(missing_ok=True)
            return self.send_json(500, {"error": "Could not save the listing: " + str(error)})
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








