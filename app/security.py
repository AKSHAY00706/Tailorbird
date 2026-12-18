import io
import time
import zipfile
from collections import defaultdict, deque
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import PlainTextResponse

from . import config

_hits: dict[str, deque] = defaultdict(deque)

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; img-src 'self' data:; object-src 'none'; "
    "frame-src blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def client_ip(request: Request) -> str:
    if config.PROXY_HOPS:
        chain = ((config.IP_HEADER and request.headers.get(config.IP_HEADER)) or request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "")).split(",")
        if len(chain) >= config.PROXY_HOPS:
            return chain[-config.PROXY_HOPS].strip()
    return request.client.host if request.client else "unknown"


def limited(ip: str) -> bool:
    now = time.monotonic()
    if len(_hits) > 10000:
        _hits.clear()
    q = _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= config.RATE_LIMIT:
        return True
    q.append(now)
    return False


async def guard(request: Request, call_next):
    if not request.url.path.startswith("/static") and limited(client_ip(request)):
        return PlainTextResponse("Too many requests. Wait a minute.", 429, {"Retry-After": "60"})
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if not origin or urlsplit(origin).netloc != request.headers.get("host"):
            return PlainTextResponse("Cross-site request blocked.", 403)
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > config.MAX_BODY:
            return PlainTextResponse("Upload is too large (5 MB max).", 413)
    response = await call_next(request)
    response.headers.update(HEADERS)
    return response


def check_docx(data: bytes) -> None:
    """Reject zip bombs before a DOCX is parsed. Used by uploads in phase 2."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        items = z.infolist()
        total = sum(i.file_size for i in items)
        packed = sum(i.compress_size for i in items) or 1
        if len(items) > 200 or total > 20 * 1024 * 1024 or total / packed > 100:
            raise ValueError("This DOCX expands too much to be safe.")
        if "word/document.xml" not in z.namelist():
            raise ValueError("This is not a Word document.")