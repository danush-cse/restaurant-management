import os
from datetime import timedelta
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
DEFAULT_UPLOAD_DIR = BASE_DIR / "static" / "uploads"


def get_config():
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    upload_dir = Path(os.environ.get("UPLOAD_DIR", DEFAULT_UPLOAD_DIR))
    upload_dir.mkdir(parents=True, exist_ok=True)

    secret = os.environ.get("SECRET_KEY")
    if not secret:
        secret_path = INSTANCE_DIR / "secret_key"
        if secret_path.exists():
            secret = secret_path.read_text(encoding="utf-8").strip()
        if not secret:
            secret = os.urandom(32).hex()
            secret_path.write_text(secret, encoding="utf-8")

    return {
        "SECRET_KEY": secret,
        "DATABASE_PATH": os.environ.get("DATABASE_PATH", str(INSTANCE_DIR / "restaurant.db")),
        "UPLOAD_DIR": str(upload_dir),
        "MAX_CONTENT_LENGTH": 2 * 1024 * 1024,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "PERMANENT_SESSION_LIFETIME": timedelta(hours=14),
        "TEMPLATES_AUTO_RELOAD": True,
        "SEND_FILE_MAX_AGE_DEFAULT": 0,
        "JSON_SORT_KEYS": False,
    }
