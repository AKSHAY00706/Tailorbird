import io
import json
import re
import subprocess
import sys
import threading
from html import escape
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from . import config

STYLES = {
    "classic": ("Georgia, 'Times New Roman', serif", "1b2a41", 10.6, ""),
    "modern": ("Calibri, 'Segoe UI', Arial, sans-serif", "1f4e79", 10.6, ""),
    "compact": ("Cambria, Georgia, serif", "6b1d2a", 9.5, ""),
    "minimal": ("Arial, Helvetica, sans-serif", "111111", 10, "h2{border:0;letter-spacing:.14em}"),
    "executive": ("Garamond, 'Palatino Linotype', Georgia, serif", "2f3e2f", 11, "h1,.sub,h2{text-align:center}h2{font-variant:small-caps;letter-spacing:.08em}"),
}
_slots = threading.Semaphore(2)

def blocks(text: str, letter: bool):
    seen_name, top = letter, not letter
    for raw in text.replace("\r", "").split("\n"):
        line = re.sub(r"[\x00-\x08\x0b-\x1f]", "", raw).strip().replace("**", "")
        if not line:
            continue
        clean = line.strip("#: ")
        if not seen_name:
            seen_name = True
            yield "name", clean
        elif not letter and clean.isupper() and len(clean) < 45:
            top = False
            yield "head", clean
        elif line.startswith(("- ", "\u2022 ")):
            yield "bullet", line[2:]
        else:
            yield ("sub" if top else "text"), line

def pdf(text: str, style: str, pages: int, letter: bool) -> bytes:
    font, color, size, extra = STYLES[style]
    body = ""
    for kind, value in blocks(text, letter):
        tag = {"name": "h1", "head": "h2", "bullet": "li"}.get(kind, "p")
        cls = ' class="sub"' if kind == "sub" else ""
        body += f"<{tag}{cls}>{escape(value)}</{tag}>"
    gap = "0 0 10px" if letter else "2px 0"
    html = (f'<meta charset="utf-8"><style>body{{margin:0;font:{size}pt/1.38 {font};color:#111}}'
            f'h1{{font-size:2em;margin:0 0 2px;color:#{color}}}.sub{{margin:1px 0;color:#444}}'
            f'h2{{font-size:1.08em;color:#{color};border-bottom:1px solid #{color};margin:12px 0 4px;break-after:avoid}}'
            f'p{{margin:{gap}}}li{{margin:1px 0 1px 17px}}{extra}</style>{body}')
    with _slots:
        try:
            run = subprocess.run([sys.executable, "-m", "app.render"], input=json.dumps({"html": html, "pages": pages}).encode(),
                                 capture_output=True, timeout=60, cwd=config.BASE)
        except subprocess.TimeoutExpired:
            raise RuntimeError("The PDF engine timed out.")
    if run.returncode != 0 or not run.stdout.startswith(b"%PDF"):
        print(run.stderr.decode(errors="replace")[-1500:])
        raise RuntimeError("PDF engine failed. Did setup install Chromium? See the terminal.")
    return run.stdout

def docx(text: str, style: str, letter: bool) -> bytes:
    font, color, size, _ = STYLES[style]
    font = font.split(",")[0].strip("' ")
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(0.7)
    for name in ("Normal", "Title", "Heading 1", "List Bullet"):
        doc.styles[name].font.name = font
    doc.styles["Normal"].font.size = Pt(size)
    for name in ("Title", "Heading 1"):
        doc.styles[name].font.color.rgb = RGBColor.from_string(color.upper())
    for kind, value in blocks(text, letter):
        if kind == "name":
            doc.add_heading(value, 0)
        elif kind == "head":
            doc.add_heading(value, 1)
        else:
            doc.add_paragraph(value, style="List Bullet" if kind == "bullet" else "Normal")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()