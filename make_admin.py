import secrets
from pathlib import Path
from app.auth import hash_password

env = Path(".env")
password, salt = secrets.token_urlsafe(12), secrets.token_bytes(16)
lines = [l for l in env.read_text("utf-8-sig").splitlines() if not l.startswith("ADMIN_")]
lines += ["ADMIN_USER=tailor", f"ADMIN_HASH={salt.hex()}:{hash_password(password, salt)}"]
env.write_text("\n".join(lines) + "\n", "utf-8")
print(f"\nSTUDIO LOGIN (shown once, save it)\n  username: tailor\n  password: {password}\n")