"""Optional PostgreSQL and private object storage for Drive Market."""
from contextlib import contextmanager
import os
import re
import sqlite3
import urllib.request

BUCKET = "drive-market-photos"


def enabled():
    mode = os.getenv("MARKETPLACE_BACKEND", "sqlite")
    if mode not in ("sqlite", "supabase"):
        raise ValueError("Unknown MARKETPLACE_BACKEND")
    return mode == "supabase"


def validate():
    if not all(os.getenv(k) for k in ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SECRET_KEY")):
        raise RuntimeError("Missing Supabase server settings")
    if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co/?", os.environ["SUPABASE_URL"]):
        raise ValueError("Expected Supabase project HTTPS URL")


class Postgres:
    """Shared queries use SQLite-style placeholders for bound values."""
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=()):
        if query == "BEGIN IMMEDIATE":
            # Serialize the existing multi-statement critical sections.
            return self.connection.execute("SELECT pg_advisory_xact_lock(7411902)")
        return self.connection.execute(query.replace("?", "%s"), params)


@contextmanager
def connect():
    import psycopg
    from psycopg.rows import dict_row
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], sslmode="require",
                             connect_timeout=10, row_factory=dict_row, prepare_threshold=None) as db:
            db.execute("SET LOCAL search_path TO drive_market, pg_catalog")
            yield Postgres(db)
    except psycopg.errors.UniqueViolation as exc:
        raise sqlite3.IntegrityError("Duplicate record") from exc


def photo_request(method, name, data=None, content_type=None):
    if not re.fullmatch(r"[a-f0-9]{32}\.(jpg|png|webp|heic|heif)", name):
        raise ValueError("Invalid photo name")
    base = os.environ["SUPABASE_URL"].rstrip("/")
    headers = {"apikey": os.environ["SUPABASE_SECRET_KEY"]}
    if content_type:
        headers["Content-Type"] = content_type
    url = f"{base}/storage/v1/object/{BUCKET}/{name}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    return urllib.request.urlopen(request, timeout=25)
