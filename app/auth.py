import hashlib, hmac, os, secrets, time
from collections import defaultdict, deque
from fastapi import HTTPException, Request
from . import config

SESSIONS: dict[str, float] = {}
_uses = defaultdict(deque)

def throttle(key: str, limit: int, seconds: int):
    q, now = _uses[key], time.monotonic()
    while q and now - q[0] > seconds:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many tries. Wait a bit.")
    q.append(now)

def enabled() -> bool:
    return config.MODE == "local" and bool(os.getenv("ADMIN_HASH"))

def hash_password(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()

def login(user: str, password: str) -> str:
    salt, digest = os.environ["ADMIN_HASH"].split(":")
    good = hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), digest)
    if not (good and hmac.compare_digest(user.encode(), os.getenv("ADMIN_USER", "").encode())):
        raise HTTPException(401, "Wrong username or password.")
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = time.time() + 8 * 3600
    return token

def signed_in(request: Request) -> bool:
    return enabled() and SESSIONS.get(request.cookies.get("session", ""), 0) > time.time()

def require(request: Request):
    if not signed_in(request):
        raise HTTPException(401, "Sign in again.")