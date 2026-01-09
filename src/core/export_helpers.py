"""Shared helpers for export modules."""
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


def _ensure_str(value, fallback_key: str = "text") -> str:
    """Ensure value is a string, extracting from dict if needed."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("summary", value.get(fallback_key, value.get("text", str(value)))))
    return str(value)


# Allowed image extensions for export embedding/copying
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def _is_valid_image(path: Path) -> bool:
    """Quick validation for image files used in exports.

    Checks: path exists, non-zero size, and has an allowed extension.
    Attempts lightweight Pillow verification if available.
    """
    try:
        if not path:
            return False
        p = Path(path)
        if not p.exists():
            return False
        if p.stat().st_size == 0:
            return False
        if p.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            return False

        try:
            from PIL import Image
        except Exception:
            return True

        try:
            with Image.open(p) as img:
                img.verify()
            return True
        except Exception:
            return False
    except Exception:
        return False


def format_date(dt: datetime) -> str:
    return dt.strftime('%Y-%m-%d') if dt else ''
