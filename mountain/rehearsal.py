"""Only used by scripts/rehearse.py, never by the web application."""

from .settings import *
from django.core.exceptions import ImproperlyConfigured

root = Path(os.environ["MM_REHEARSAL"]).resolve()
if not DEMO or not root.name.startswith("mm-pg-") or not (root / "marker").is_file():
    raise ImproperlyConfigured("Run the isolated rehearsal script")
MEDIA_ROOT = root / "private"
if os.getenv("MM_SNAPSHOT"):
    DATABASES["default"]["NAME"] = root / "snapshot.sqlite3"
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "HOST": str(root),
            "PORT": "5449",
            "USER": "rehearsal",
            "NAME": "copydb",
        }
    }
