# Tailorbird

Tailors your resume and writes a cover letter for a specific job. Plain, ATS-friendly output, no invented skills.

- **Public mode:** upload a resume, paste a job, download PDF or DOCX. Nothing is stored on the server.
- **Local Studio:** saved profiles and history on your own computer, behind a login.

Python, FastAPI, Playwright (PDF). Runs on Groq or NVIDIA free API keys.

## Run locally

1. Install Python 3.11+.
2. `python -m venv .venv`, then `.\.venv\Scripts\pip install -r requirements.txt` and `.\.venv\Scripts\python -m playwright install chromium`.
3. Copy `.env.example` to `.env` and add `GROQ_API_KEY`.
4. `.\run.ps1`, then open http://127.0.0.1:8010. For the Studio run `python make_admin.py` once and open /studio.

## Deploy

The `Dockerfile` and `railway.toml` deploy it on Railway in public mode. In Railway set `GROQ_API_KEY` and `CLIENT_IP_HEADER=x-real-ip` as variables, never in the repo.