"""Local demonstration mailbox. No network delivery or shared reset links."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from django.core.mail.backends.filebased import EmailBackend
from django.core.exceptions import ImproperlyConfigured
from django.conf import settings


class PrivateMailbox(EmailBackend):
    def __init__(self, *args, file_path=None, **kwargs):
        directory = Path(file_path or settings.EMAIL_FILE_PATH)
        if not settings.DEMO or directory.is_symlink():
            raise ImproperlyConfigured("Use a private demonstration mailbox.")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.stat().st_uid != os.getuid():
            raise ImproperlyConfigured("Mailbox must belong to the current user.")
        directory.chmod(0o700)
        super().__init__(*args, file_path=directory, **kwargs)

    def open(self):
        if self.stream is not None:
            return False
        self.stream = NamedTemporaryFile(
            dir=self.file_path, prefix="demo-", suffix=".log", delete=False
        )
        return True
