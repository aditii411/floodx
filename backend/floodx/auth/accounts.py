"""User accounts: scrypt password hashes in SQLite + HMAC-signed session tokens (stdlib only).

Env: FLOODX_USERS_DB (default floodx_users.db), FLOODX_AUTH_SECRET (set it! otherwise a random
per-process secret is used and everyone is signed out on restart), FLOODX_TOKEN_TTL_HOURS (12),
FLOODX_RESCUE_INVITE_CODE (rescue_team sign-up needs it; empty disables self-registration as rescue team).
"""
from __future__ import annotations

import base64, hashlib, hmac, json, logging, os, re, secrets, sqlite3, time, uuid

log = logging.getLogger("floodx.accounts")
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,200}\.[^@\s]{2,}$")
ROLES = ("user", "rescue_team")
_secret_cache: bytes | None = None
_fails: dict[str, list[float]] = {}
MAX_FAILS, FAIL_WINDOW_S = 5, 300

DEMO_ACCOUNTS = [
    ("demo.user@floodx.local", "Demo@1234", "Demo Citizen", "user"),
    ("rescue.demo@floodx.local", "Rescue@1234", "Rescue Team Alpha", "rescue_team"),
]


class AccountError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message); self.message, self.status = message, status


def _secret() -> bytes:
    global _secret_cache
    if _secret_cache is None:
        s = os.getenv("FLOODX_AUTH_SECRET", "")
        if not s:
            s = secrets.token_hex(32)
            log.warning("FLOODX_AUTH_SECRET not set: using a random per-process secret (sessions end on restart)")
        _secret_cache = s.encode()
    return _secret_cache


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(os.getenv("FLOODX_USERS_DB", "floodx_users.db"))
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE, name TEXT NOT NULL, role TEXT NOT NULL,
        pw_hash TEXT NOT NULL, is_demo INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL)""")
    return c


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got.hex(), h)
    except Exception:
        return False


_DUMMY = hash_password("not-a-real-password")  # equalises timing for unknown emails


def public(row) -> dict:
    return {"id": row["id"], "email": row["email"], "name": row["name"], "role": row["role"], "is_demo": bool(row["is_demo"])}


def create_user(email: str, password: str, name: str, role: str = "user", invite_code: str = "", demo: bool = False) -> dict:
    email, name = email.strip().lower(), " ".join(name.split())
    if not _EMAIL.match(email): raise AccountError("Enter a valid email address", 422)
    if not 1 <= len(name) <= 60: raise AccountError("Name must be 1-60 characters", 422)
    if len(password) < 8 or len(password) > 128 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AccountError("Password must be 8+ characters with at least one letter and one number", 422)
    if role not in ROLES: raise AccountError("Role must be user or rescue_team", 422)
    if role == "rescue_team" and not demo:
        code = os.getenv("FLOODX_RESCUE_INVITE_CODE", "")
        if not code: raise AccountError("Rescue team sign-up is disabled on this server", 403)
        if not hmac.compare_digest(invite_code.encode(), code.encode()): raise AccountError("Invalid rescue team invite code", 403)
    uid = uuid.uuid4().hex[:12]
    try:
        with _db() as c:
            c.execute("INSERT INTO users VALUES (?,?,?,?,?,?,?)", (uid, email, name, role, hash_password(password), int(demo), time.time()))
            return public(c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
    except sqlite3.IntegrityError:
        raise AccountError("An account with this email already exists", 409)


def authenticate(email: str, password: str) -> dict:
    key = email.strip().lower()
    now = time.time()
    recent = [t for t in _fails.get(key, []) if now - t < FAIL_WINDOW_S]
    if len(recent) >= MAX_FAILS: raise AccountError("Too many failed attempts. Try again in a few minutes.", 429)
    with _db() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (key,)).fetchone()
    ok = verify_password(password, row["pw_hash"] if row else _DUMMY)
    if not (row and ok):
        if len(_fails) > 5000: _fails.clear()
        _fails[key] = recent + [now]
        raise AccountError("Incorrect email or password", 401)
    _fails.pop(key, None)
    return public(row)


def make_token(user: dict) -> str:
    ttl = float(os.getenv("FLOODX_TOKEN_TTL_HOURS", "12")) * 3600
    body = base64.urlsafe_b64encode(json.dumps({"sub": user["id"], "exp": int(time.time() + ttl)}).encode()).decode().rstrip("=")
    sig = base64.urlsafe_b64encode(hmac.new(_secret(), body.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    return f"{body}.{sig}"


def verify_token(token: str | None) -> dict | None:
    try:
        body, sig = (token or "").split(".")
        good = base64.urlsafe_b64encode(hmac.new(_secret(), body.encode(), hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(sig, good): return None
        p = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if p["exp"] < time.time(): return None
        with _db() as c:
            row = c.execute("SELECT * FROM users WHERE id=?", (p["sub"],)).fetchone()
        return public(row) if row else None
    except Exception:
        return None


def seed_demo_users() -> list[str]:
    made = []
    for email, pw, name, role in DEMO_ACCOUNTS:
        try: create_user(email, pw, name, role, demo=True); made.append(email)
        except AccountError as e:
            if e.status != 409: raise
    return made
