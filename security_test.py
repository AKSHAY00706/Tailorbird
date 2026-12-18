"""Attacks a running copy of the app. doctor.py starts one and runs this for you."""
import io
import os
import sys
import zipfile
import httpx

BASE = os.environ.get("TB_BASE", "http://127.0.0.1:8010")
c = httpx.Client(base_url=BASE, timeout=30)
OK = {"Origin": BASE}
bad = 0

def check(name, cond, info=""):
    global bad
    bad += 0 if cond else 1
    print(("PASS  " if cond else "FAIL  ") + name, info)

up = lambda name, data, headers=OK: c.post("/api/extract", headers=headers, files={"file": (name, data)}).status_code
r = c.get("/")
check("security headers present", "content-security-policy" in r.headers and r.headers.get("x-content-type-options") == "nosniff")
check("API docs hidden", c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404)
check("private data needs login", c.get("/api/profile").status_code == 401)
check("studio needs login", c.get("/studio", follow_redirects=False).status_code in (307, 404))
check("cross-site POST blocked", up("a.pdf", b"x", {"Origin": "http://evil.example"}) == 403)
check("POST without Origin blocked", up("a.pdf", b"x", {}) == 403)
check("6 MB upload refused", up("a.pdf", b"0" * 6_000_000) == 413)
check("fake PDF refused", up("a.pdf", b"hello") == 400)
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("word/document.xml", b"0" * 30_000_000)
check("zip bomb refused", up("a.docx", buf.getvalue()) == 400, f"({len(buf.getvalue())} bytes sent, 30 MB inside)")
check("path traversal blocked", c.get("/static/%2e%2e/.env").status_code != 200)
check("wrong Host header refused", c.get("/", headers={"Host": "evil.example"}).status_code == 400)
codes = [c.post("/api/login", headers=OK, json={"user": "' OR 1=1 --", "password": "x"}).status_code]
codes += [c.post("/api/login", headers=OK, json={"user": "tailor", "password": f"guess{i}"}).status_code for i in range(6)]
check("login: injection and guessing rejected, then throttled (or login disabled)",
      (codes[0] == 401 and 429 in codes and 200 not in codes) or set(codes) == {404}, str(codes))
check("rate limit kicks in", 429 in [c.get("/health").status_code for _ in range(80)])
print("\nAll passed." if not bad else f"\n{bad} FAILED.")
sys.exit(1 if bad else 0)