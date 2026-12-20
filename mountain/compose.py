"""Local container demonstration only. No shared host database or host credentials."""

from .settings import *

if not DEMO:
    raise RuntimeError("The Compose profile is for demonstrations only")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": "db",
        "NAME": "demo",
        "USER": "demo",
        "PASSWORD": Path("/run/secrets/database").read_text().strip(),
    }
}
