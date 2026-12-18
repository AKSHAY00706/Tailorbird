"""Runs in its own process so Chromium never fights with the web server's event loop."""
import io
import json
import sys
from playwright.sync_api import sync_playwright
from pypdf import PdfReader

def main():
    job = json.loads(sys.stdin.buffer.read())
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(java_script_enabled=False)
        page.route("**/*", lambda r: r.abort())
        page.set_content(job["html"])
        for scale in (1, 0.94, 0.88, 0.82, 0.76):
            out = page.pdf(format="A4", scale=scale, margin=dict.fromkeys(("top", "bottom", "left", "right"), "15mm"))
            if len(PdfReader(io.BytesIO(out)).pages) <= job["pages"]:
                break
        browser.close()
    sys.stdout.buffer.write(out)

main()