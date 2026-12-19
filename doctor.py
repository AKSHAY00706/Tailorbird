"""Tailorbird doctor. Usage: python doctor.py [--live] [--docker]"""
import importlib, io, os, re, shutil, subprocess, sys, time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
PY = sys.executable
LIVE, DOCKER = "--live" in sys.argv, "--docker" in sys.argv
PORT, BASE = "8099", "http://127.0.0.1:8099"
OK = {"Origin": BASE}
report, count = [], {"PASS": 0, "WARN": 0, "FAIL": 0}

def say(text=""):
    print(text)
    report.append(text)

def mark(level, name, info=""):
    count[level] += 1
    say(f"{level:<5} {name}" + (f"  -> {info}" if info else ""))

def check(cond, name, info="", level="FAIL"):
    mark("PASS" if cond else level, name, "" if cond else info)
    return cond

def run(cmd, timeout=120, env=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT, env=env)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as e:
        return 1, str(e)

def start(extra):
    proc = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--port", PORT, "--no-access-log"],
                            env={**os.environ, **extra}, cwd=ROOT, stdout=open(ROOT / "doctor_server.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(40):
        try:
            if httpx.get(BASE + "/health", timeout=1).status_code == 200:
                break
        except Exception:
            time.sleep(0.5)
    return proc

def stop(proc):
    proc.terminate()
    try:
        proc.wait(8)
    except Exception:
        proc.kill()

say("== Environment ==")
check(sys.version_info >= (3, 11), "Python 3.11+", sys.version.split()[0])
check((ROOT / ".venv").exists(), "virtual environment exists", level="WARN")
bad = []
for mod in "fastapi uvicorn jinja2 multipart dotenv pydantic groq openai pypdf docx httpx playwright".split():
    try:
        importlib.import_module(mod)
    except Exception:
        bad.append(mod)
check(not bad, "all packages import", ", ".join(bad))
rc, o = run([PY, "-m", "pip", "check"])
check(rc == 0, "pip dependency check", o[-200:])
rc, o = run([PY, "-c", "from playwright.sync_api import sync_playwright as s\nwith s() as p:\n    p.chromium.launch().close()"], 90)
check(rc == 0, "Chromium launches (PDF engine)", o[-250:])
rc, o = run([PY, "-c", "import app.main"], env={**os.environ, "APP_MODE": "public"})
check(rc == 0, "app imports cleanly", o[-300:])

say("\n== Files ==")
need = ("requirements.txt .env.example .gitignore .dockerignore Dockerfile render.yaml run.ps1 app/main.py app/config.py app/security.py "
        "app/auth.py app/db.py app/llm.py app/parse.py app/export.py app/render.py app/routes.py app/templates/index.html "
        "app/templates/login.html app/templates/404.html app/static/app.js app/static/app.css app/static/style.css "
        "app/static/theme.js app/static/favicon.svg app/static/lost.css app/static/lost.js").split()
gone = [f for f in need if not (ROOT / f).exists()]
check(not gone, "all expected files present", ", ".join(gone))
check((ROOT / "README.md").exists(), "README.md exists", "add one for GitHub", "WARN")
req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
src = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in (ROOT / "app").glob("*.py"))
mapping = {"fastapi": "fastapi", "docx": "python-docx", "dotenv": "python-dotenv", "openai": "openai", "pypdf": "pypdf",
           "playwright": "playwright", "pydantic": "pydantic", "httpx": "httpx", "groq": "groq", "uvicorn": "uvicorn"}
lack = [pkg for mod, pkg in mapping.items() if re.search(rf"^\s*(import|from)\s+{mod}\b", src, re.M) and pkg not in req]
check(not lack, "requirements.txt covers every import", ", ".join(lack))

say("\n== Config and secrets ==")
envf = ROOT / ".env"
env_text = envf.read_text(encoding="utf-8-sig") if envf.exists() else ""
has = lambda k: re.search(rf"^{k}=\S+", env_text, re.M) is not None
check(envf.exists(), ".env exists")
check(has("GROQ_API_KEY") or has("NVIDIA_API_KEY"), "an AI key is set in .env", level="WARN")
check(has("ADMIN_HASH"), "Studio login configured", "run make_admin.py", "WARN")

rc, _ = run(["git", "rev-parse", "--is-inside-work-tree"])
git = rc == 0
if git:
    rc, o = run(["git", "ls-files", "-co", "--exclude-standard"])
    files = [f for f in o.splitlines() if f and (ROOT / f).is_file()]
else:
    skip = {".venv", "data", ".git", "__pycache__"}
    files = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and not (set(p.relative_to(ROOT).parts) & skip) and p.name != ".env"]
PATS = {"Groq key": r"gsk_[A-Za-z0-9]{20,}", "NVIDIA key": r"nvapi-[A-Za-z0-9_\-]{20,}", "OpenAI-style key": r"sk-[A-Za-z0-9]{20,}",
        "admin hash": r"ADMIN_HASH=[0-9a-f]{20,}", "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY"}
PII = {"personal email": r"[\w.+-]+@(?:gmail|yahoo|outlook|hotmail)\.com", "phone number": r"\+91[ -]?\d{5}[ -]?\d{5}"}
DANGER = {r"\binnerHTML\b": "innerHTML", r"\beval\(": "eval()", r"shell=True": "shell=True", r"os\.system": "os.system",
          r"\bpickle\b": "pickle", r"execute\(\s*f[\"']": "f-string SQL", r"verify=False": "verify=False"}
secrets, pii, danger = [], [], []
for f in files:
    p = ROOT / f
    if p.suffix.lower() in {".png", ".jpg", ".ico", ".woff2", ".pdf", ".docx", ".db"} or p.stat().st_size > 2_000_000:
        continue
    text = p.read_text(encoding="utf-8", errors="ignore")
    secrets += [f"{f}: {n}" for n, pat in PATS.items() if re.search(pat, text)]
    pii += [f"{f}: {n}" for n, pat in PII.items() if re.search(pat, text)]
    if f.startswith("app/"):
        danger += [f"{f}: {n}" for pat, n in DANGER.items() if re.search(pat, text)]
check(not secrets, "no keys or hashes in files that would be pushed", "; ".join(secrets))
check(not pii, "no personal emails or phone numbers in pushed files", "; ".join(pii), "WARN")
check(not danger, "no risky code patterns in app/", "; ".join(danger), "WARN")
risky = [f for f in files if f == ".env" or f.endswith(".db") or f.startswith("data/")]
check(not risky, "no .env or database in the push list", ", ".join(risky))
docs = [f for f in files if f.lower().endswith((".pdf", ".docx"))]
check(not docs, "no resumes (PDF/DOCX) in the push list", ", ".join(docs), "WARN")
big = [f for f in files if (ROOT / f).stat().st_size > 5_000_000]
check(not big, "no files over 5 MB", ", ".join(big), "WARN")

say("\n== Git ==")
if not git:
    mark("WARN", "not a git repo yet", "fine, we will git init when pushing")
else:
    rc, o = run(["git", "remote", "get-url", "origin"])
    check(rc == 0 and "akshay00706/tailorbird" in o.lower(), "remote points to AKSHAY00706/Tailorbird", o or "no remote set yet", "WARN")
    for path in [".env", "data/tailorbird.db", ".venv/x", "app/__pycache__/x.pyc", "doctor_report.txt"]:
        rc, _ = run(["git", "check-ignore", "-q", path])
        check(rc == 0, f"{path} is git-ignored")
    rc, tracked = run(["git", "ls-files"])
    check(not [t for t in tracked.splitlines() if t == ".env" or t.startswith("data/")], "no secrets already tracked")
    rc, _ = run(["git", "rev-parse", "HEAD"])
    if rc == 0:
        rc, o = run(["git", "log", "--all", "--oneline", "-G", "gsk_" + "[A-Za-z0-9]" * 8])
        check(not o.strip(), "no Groq key in git history", o[:200])
    rc, o = run(["git", "branch", "--show-current"])
    say(f"INFO  branch: {o or '(none yet)'}")
tops = {}
for f in files:
    k = f.split("/")[0] if "/" in f else "(root)"
    tops[k] = tops.get(k, 0) + 1
say(f"INFO  {len(files)} files would be pushed: " + ", ".join(f"{k}={v}" for k, v in sorted(tops.items())))

say("\n== Deploy files ==")
df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
check("USER " in df, "Dockerfile runs as a non-root user")
check("APP_MODE=public" in df, "Dockerfile sets public mode")
check(".env" in (ROOT / ".dockerignore").read_text(encoding="utf-8"), ".dockerignore excludes .env")
rt = (ROOT / "render.yaml").read_text(encoding="utf-8")
check("APP_MODE" in rt and "sync: false" in rt, "render.yaml: public mode, key not stored in the file")
if DOCKER:
    if shutil.which("docker"):
        rc, o = run(["docker", "build", "-t", "tailorbird-check", "."], 1500)
        check(rc == 0, "docker build", o[-400:])
    else:
        mark("WARN", "docker not installed", "optional, Render builds it for you")
else:
    say("INFO  skipped docker build (run: python doctor.py --docker)")

say("\n== Logic (no AI needed) ==")
try:
    from app import llm
    check(hasattr(llm, "ats_match"), "latest llm.py patch is installed", "re-run the previous paste block")
    mat = "JANE DOE\nB.E. Computer Science, Test University, Chennai (2021-2025)\nCGPA: 7.71\nPython, Java\nQA Intern, Acme, May 25 2026 - Oct 15 2026\nBuilt a water quality predictor using Python."
    prof = {"name": "Jane Doe", "contact": ["a@x.com"], "skills": [{"group": "Programming", "items": ["Python", "Java"]}],
            "experience": [{"title": "QA Intern", "org": "Acme", "dates": "May 25 2026 - Oct 15 2026", "bullets": []}],
            "projects": [{"name": "Water", "bullets": ["Built a water quality predictor using Python."]}],
            "education": [{"degree": "B.E. Computer Science", "school": "Test University, Chennai", "dates": "2021-2025", "details": ["- CGPA: 7.71"]}],
            "certifications": [], "languages": [], "other": []}
    tail = {"summary": "Computer Science graduate with Python skills.", "skills": [{"group": "Programming", "items": ["Python", "Linux"]}],
            "projects": [{"i": 0, "bullets": ["Built a scalable Docker pipeline."]}]}
    text = llm.assemble(prof, tail, 1, mat)
    check("EDUCATION" in text and "Test University" in text, "education is always kept")
    check("Linux" not in text, "invented skill is removed")
    check("Docker" not in text and "water quality predictor" in text, "ungrounded bullet falls back to your original")
    check("- CGPA: 7.71" in text and "- - " not in text, "no doubled dashes")
    check("May 2026" in text and "May 25" not in text, "dates are tidied")
    cut = {k: v for k, v in prof.items() if k != "education"}
    check(llm.missing_lines(mat, cut), "dropped education is detected")
    cover = llm.letter(prof, {"letter": ["Dear Hiring Manager,", "One.", "Two."], "company": "Acme", "role": "Dev"}, "Jane Doe")
    check(cover.count("Dear ") == 1 and "Acme" in cover and cover.endswith("Jane Doe"), "cover letter is assembled correctly")
except Exception as e:
    mark("FAIL", "logic tests crashed", repr(e)[:250])

say("\n== Live app (public mode, like Render) ==")
sample = "JANE DOE\nBackend Developer | Python\njane@example.com | Pune\n\nSUMMARY\nComputer Science graduate with Python skills.\n\nSKILLS\nProgramming: Python, Java\n\nEDUCATION\nB.E. Computer Science, Test University | 2021-2025\n- CGPA: 7.8"
srv = start({"APP_MODE": "public", "RATE_LIMIT_PER_MINUTE": "300"})
try:
    c = httpx.Client(base_url=BASE, timeout=90)
    home, lost = c.get("/"), c.get("/nope")
    check(home.status_code == 200, "home page loads")
    check(lost.status_code == 404 and "404" in lost.text, "custom 404 page")
    assets = set(re.findall(r'(?:href|src)="(/static/[^"]+)"', home.text + lost.text))
    badassets = [a for a in sorted(assets) if c.get(a).status_code != 200]
    check(not badassets, f"{len(assets)} static assets load", ", ".join(badassets))
    from docx import Document
    d = Document()
    d.add_paragraph("Jane Doe test resume")
    buf = io.BytesIO()
    d.save(buf)
    r = c.post("/api/extract", headers=OK, files={"file": ("a.docx", buf.getvalue())})
    check(r.status_code == 200 and "Jane Doe" in r.text, "DOCX upload is read")
    pdf = b""
    for style in ["classic", "modern", "compact", "minimal", "executive"]:
        r = c.post("/api/export", headers=OK, json={"text": sample, "kind": "resume", "fmt": "pdf", "style": style, "pages": 1})
        good = r.status_code == 200 and r.content.startswith(b"%PDF")
        check(good, f"PDF export ({style})", r.text[:200])
        pdf = r.content if good and style == "classic" else pdf
        r = c.post("/api/export", headers=OK, json={"text": sample, "kind": "resume", "fmt": "docx", "style": style, "pages": 1})
        check(r.status_code == 200 and r.content.startswith(b"PK"), f"DOCX export ({style})", r.text[:200])
    r = c.post("/api/export", headers=OK, json={"text": "Jane\nhello\nthere", "kind": "letter", "fmt": "pdf", "style": "classic", "pages": 1})
    check(r.status_code == 200 and r.content.startswith(b"%PDF"), "cover letter PDF export", r.text[:200])
    if pdf:
        from pypdf import PdfReader
        check(len(PdfReader(io.BytesIO(pdf)).pages) == 1, "1-page resume really is 1 page")
        r = c.post("/api/extract", headers=OK, files={"file": ("a.pdf", pdf)})
        check(r.status_code == 200 and "JANE" in r.text.upper(), "PDF round trip (export then upload)")
    check(c.post("/api/generate", headers=OK, json={"resume": "x", "job": "short"}).status_code == 422, "short job description rejected")
    check(c.post("/api/generate", headers=OK, json={"resume": "x", "job": "y" * 60, "pages": 9}).status_code == 422, "bad page count rejected")
    check(c.get("/studio").status_code == 404 and c.get("/api/people").status_code == 401, "Studio and private data are off in public mode")
    if LIVE:
        material = ("JANE DOE\nBackend Developer\njane@example.com | +1 555 0100 | Pune\nSummary\nComputer Science graduate.\nSkills\nPython, Java, Git\n"
                    "Projects\nWater Quality Predictor\n- Built a model that predicts water quality from sensor data using Python and scikit-learn.\n"
                    "Student Marketplace\n- Created a website where students list and sell items.\nInternship\nQA Intern, Acme Labs, May 2026 - Oct 2026\n"
                    "Education\nB.E. Computer Science, Test University, Chennai, 2021-2025\nCGPA: 7.71\nHigher Secondary, Test School, 2019-2021, 74%\n"
                    "Certifications\nNPTEL Python for Data Science\nLanguages\nEnglish, Tamil")
        job = "Junior Python Backend Developer at Zeta Systems. Build and test REST APIs in Python, work with SQL databases, use Git, write clean tested code, and collaborate with a small team."
        t0 = time.time()
        r = c.post("/api/generate", headers=OK, json={"resume": material, "extra": "", "job": job, "pages": 1, "tone": "plain", "focus": ""})
        if r.status_code == 200:
            g, res = r.json(), r.json()["resume"]
            check(f"{time.time() - t0:.0f}s" and True, f"live generation finished in {time.time() - t0:.0f}s")
            check("EDUCATION" in res and "Test University" in res and "Test School" in res, "live: both schools kept")
            check("NPTEL" in res and "Tamil" in res, "live: certification and languages kept")
            check(not re.search(r"\b(spearheaded|passionate|leverag\w+|synergy|eager|aspiring|excited|proven|rigorous|showcas\w+)\b", res + g["cover_letter"], re.I), "live: no banned words")
            check(not re.search(r"^- - ", res, re.M), "live: no doubled dashes")
            check(not re.search("[\u2010-\u2015\u2212]", res + g["cover_letter"]), "live: plain hyphens only (ATS safe)")
            check(g["cover_letter"].count("Dear ") == 1 and "Sincerely" in g["cover_letter"], "live: cover letter structure")
            check(not g["warnings"], "live: no ungrounded terms", ", ".join(g["warnings"]), "WARN")
            say(f"INFO  ATS match: {g.get('match')}")
            say("\n-- sample resume --\n" + res + "\n\n-- sample cover letter --\n" + g["cover_letter"] + "\n")
        else:
            mark("FAIL", "live generation", f"{r.status_code} {r.text[:250]}")
    else:
        say("INFO  skipped real AI test (run: python doctor.py --live)")
except Exception as e:
    mark("FAIL", "live app tests crashed", repr(e)[:300])
finally:
    stop(srv)

say("\n== Security attacks ==")
srv = start({"APP_MODE": "public", "RATE_LIMIT_PER_MINUTE": "60"})
try:
    rc, o = run([PY, "security_test.py"], 180, {**os.environ, "TB_BASE": BASE, "PYTHONIOENCODING": "utf-8"})
    for line in o.splitlines():
        if line.startswith(("PASS", "FAIL")):
            count[line[:4]] += 1
            say(line)
    if rc not in (0, 1):
        mark("FAIL", "security_test.py crashed", o[-300:])
finally:
    stop(srv)

say(f"\n== SUMMARY: {count['PASS']} passed, {count['WARN']} warnings, {count['FAIL']} failed ==")
(ROOT / "doctor_report.txt").write_text("\n".join(report), encoding="utf-8")
say("Report saved to doctor_report.txt. Paste the output (or that file) back to me.")
sys.exit(1 if count["FAIL"] else 0)