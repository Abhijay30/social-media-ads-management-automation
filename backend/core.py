import hashlib
import logging
import os
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from fastapi import HTTPException, Request
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
# OAuth exchanges can place credential values in provider query parameters.
logging.getLogger("httpx").setLevel(logging.WARNING)
DATABASE_URL = os.getenv("DATABASE_URL", "")
ORIGIN = os.getenv("APP_ORIGIN", "http://127.0.0.1:4173").rstrip("/")
MEDIA_ORIGIN = os.getenv("PUBLIC_MEDIA_ORIGIN", "").rstrip("/")
SECRET = os.getenv("APP_SECRET_KEY", "")
FERNET_KEY = os.getenv("TOKEN_ENCRYPTION_KEY", "")
MEDIA_DIR = Path(os.getenv("MEDIA_DIR", str(ROOT / ".local/media"))).resolve()
COOKIE = "postroom_session"
PASSWORDS = PasswordHasher()
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(24))
PLATFORMS = ("linkedin", "instagram", "facebook")
CATEGORIES = ("Educational", "Promotional", "Informational", "Engagement", "Industry",
              "Tips and tutorials", "Showcase", "Testimonials", "Announcements", "Lead generation")


def utcnow():
    return datetime.now(timezone.utc)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def cipher():
    return Fernet(FERNET_KEY.encode())


def validate_runtime():
    if not DATABASE_URL or len(SECRET) < 32:
        raise RuntimeError("Set DATABASE_URL and an APP_SECRET_KEY of at least 32 characters.")
    cipher()
    for origin in filter(None, (ORIGIN, MEDIA_ORIGIN)):
        parsed = urlsplit(origin)
        loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if not parsed.hostname or parsed.username or parsed.path or parsed.query or parsed.fragment:
            raise RuntimeError("Origins must be scheme and host only.")
        if parsed.scheme != "https" and not (loopback and parsed.scheme == "http" and origin == ORIGIN):
            raise RuntimeError("Public origins require HTTPS.")


@contextmanager
def db():
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5,
                         options="-c timezone=UTC") as conn:
        yield conn


def migrate():
    with db() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(290111)")
        conn.execute("CREATE TABLE IF NOT EXISTS migrations (version text PRIMARY KEY, applied_at timestamptz DEFAULT now())")
        for path in sorted((ROOT / "backend/sql").glob("*.sql")):
            if conn.execute("SELECT 1 FROM migrations WHERE version=%s", (path.name,)).fetchone():
                continue
            conn.execute(path.read_text(), prepare=False)
            conn.execute("INSERT INTO migrations(version) VALUES (%s)", (path.name,))
            print(f"Applied {path.name}")


def session_hash(request: Request):
    return digest(request.cookies.get(COOKIE, ""))


def user(conn, request):
    result = conn.execute(
        """SELECT u.id,u.email,u.name FROM users u JOIN sessions s ON s.user_id=u.id
           WHERE s.token_hash=%s AND s.expires_at>now()""", (session_hash(request),)
    ).fetchone()
    if not result:
        raise HTTPException(401, "Sign in to continue.")
    return result


def tenant(conn, request, business_id, owner=False):
    actor = user(conn, request)
    row = conn.execute(
        """SELECT b.*,m.role FROM businesses b JOIN members m ON m.business_id=b.id
           WHERE b.id=%s AND m.user_id=%s""", (business_id, actor["id"])
    ).fetchone()
    if not row:
        raise HTTPException(404, "Business not found.")
    if owner and row["role"] != "owner":
        raise HTTPException(403, "This action requires the business owner.")
    return row, actor


def new_session(conn, response, user_id):
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO sessions VALUES (%s,%s,%s)",
                 (digest(token), user_id, utcnow() + timedelta(days=7)))
    response.set_cookie(COOKIE, token, httponly=True, secure=ORIGIN.startswith("https://"),
                        samesite="lax", max_age=7 * 86400, path="/")


def matches_password(password, encoded):
    try:
        return PASSWORDS.verify(encoded, password)
    except VerificationError:
        return False


def rate_limit(key, cap, seconds):
    with db() as conn:
        attempts = conn.execute(
            """INSERT INTO request_limits VALUES (%s,1,now()+make_interval(secs=>%s))
               ON CONFLICT(key) DO UPDATE SET
               attempts=CASE WHEN request_limits.until_at<=now() THEN 1 ELSE request_limits.attempts+1 END,
               until_at=CASE WHEN request_limits.until_at<=now() THEN excluded.until_at ELSE request_limits.until_at END
               RETURNING attempts""", (key, seconds)
        ).fetchone()["attempts"]
    if attempts > cap:
        raise HTTPException(429, "Too many requests. Try again shortly.")


def audit(conn, business_id, action, actor=None, post_id=None, **details):
    conn.execute("INSERT INTO audit(business_id,user_id,post_id,action,details) VALUES (%s,%s,%s,%s,%s)",
                 (business_id, actor, post_id, action, Jsonb(details)))


def notify(conn, business_id, kind, message):
    conn.execute(
        """INSERT INTO notifications(business_id,kind,message)
           SELECT id,%s,%s FROM businesses WHERE id=%s AND notifications""", (kind, message, business_id)
    )


if __name__ == "__main__":
    validate_runtime()
    migrate()
