FROM python:3.12-slim
WORKDIR /srv
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright APP_MODE=public TRUSTED_PROXY_HOPS=1
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && pip install --no-cache-dir -r requirements.txt && playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*
COPY app ./app
RUN useradd -m bird
USER bird
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers"]