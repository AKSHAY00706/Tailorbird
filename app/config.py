import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")

MODE = os.getenv("APP_MODE", "local")
RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))
PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))
HOSTS = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
if os.getenv("RAILWAY_PUBLIC_DOMAIN"):
    HOSTS += [os.environ["RAILWAY_PUBLIC_DOMAIN"], "healthcheck.railway.app"]
IP_HEADER = os.getenv("CLIENT_IP_HEADER", "").lower()
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
MAX_BODY = 5 * 1024 * 1024