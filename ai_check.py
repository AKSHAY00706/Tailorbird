"""Tests the AI connection directly and prints the real error. Never prints your key."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import config, llm

def show(e):
    print("  type:", type(e).__name__)
    print("  status:", getattr(e, "status_code", "n/a"))
    print("  message:", str(e)[:500])
    resp = getattr(e, "response", None)
    if resp is not None:
        for k in ("retry-after", "x-ratelimit-remaining-tokens", "x-ratelimit-reset-tokens", "x-ratelimit-remaining-requests"):
            if resp.headers.get(k):
                print(f"  {k}: {resp.headers.get(k)}")

print("provider:", os.getenv("LLM_PROVIDER", "groq"), "| model:", os.getenv("LLM_MODEL") or "openai/gpt-oss-120b",
      "| key set:", bool(os.getenv("GROQ_API_KEY") or os.getenv("NVIDIA_API_KEY")))
print("\n1. tiny test call")
try:
    print("  OK:", llm._chat('Reply with JSON {"ok": true}', "ping", 200, 0))
except Exception as e:
    print("  FAILED")
    show(e)
    sys.exit(1)

material = ("JANE DOE\nBackend Developer\njane@example.com | Pune\nSkills\nPython, Java, Git\nProjects\nWater Quality Predictor\n"
            "- Built a model that predicts water quality using Python and scikit-learn.\nEducation\nB.E. Computer Science, Test University, 2021-2025")
job = "Junior Python Backend Developer at Zeta Systems. Build and test REST APIs in Python, work with SQL databases, use Git, and write clean tested code."
print("\n2. full generation (3 AI calls)")
try:
    t0 = time.time()
    out = llm.generate(material, "", job, 1)
    print(f"  OK in {time.time() - t0:.0f}s, resume has {len(out['resume'])} characters")
except Exception as e:
    print("  FAILED")
    show(e)
    sys.exit(1)