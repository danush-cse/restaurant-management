import uuid
from pathlib import Path

from flask import current_app
from PIL import Image, UnidentifiedImageError

from services.errors import AppError

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def save_image(file_storage, folder):
    if file_storage is None or not file_storage.filename:
        return None
    ext = Path(file_storage.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError("Upload a PNG, JPG, WEBP, or GIF image")
    dest_dir = Path(current_app.config["UPLOAD_DIR"]) / folder
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    path = dest_dir / filename
    file_storage.save(path)
    try:
        with Image.open(path) as image:
            image.verify()
    except (UnidentifiedImageError, OSError):
        path.unlink(missing_ok=True)
        raise AppError("That file is not a valid image")
    return f"uploads/{folder}/{filename}"


def delete_image(relative):
    if not relative:
        return
    path = _safe_path(relative)
    if path and path.is_file():
        path.unlink()


def _safe_path(relative):
    if not isinstance(relative, str) or ".." in Path(relative).parts:
        return None
    prefix = "uploads/"
    if not relative.startswith(prefix):
        return None
    return Path(current_app.config["UPLOAD_DIR"]) / relative[len(prefix):]
