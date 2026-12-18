"""Exercise the SQLite online backup API without replacing the source."""

import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from datetime import datetime
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.conf import settings


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--keep", action="store_true")

    def handle(self, keep, **kwargs):
        if connection.vendor != "sqlite":
            raise CommandError("SQLite only")
        connection.ensure_connection()
        with TemporaryDirectory() as tmp:
            name = ".local-backup-" + datetime.now().strftime("%Y%m%d%H%M%S%f")
            path = (settings.BASE_DIR if keep else Path(tmp)) / name
            path.touch(mode=0o600, exist_ok=False)
            with (
                closing(sqlite3.connect(path)) as backup,
                closing(sqlite3.connect(Path(tmp) / "restore.sqlite3")) as restored,
            ):
                connection.connection.backup(backup)
                restored.execute("CREATE TABLE scratch(id INTEGER)")
                backup.backup(restored)
                if (
                    restored.execute("pragma integrity_check").fetchall() != [("ok",)]
                    or restored.execute("pragma foreign_key_check").fetchall()
                ):
                    raise CommandError("Integrity failure")
                if list(backup.iterdump()) != list(restored.iterdump()):
                    raise CommandError("Restored logical data differs")
                metrics = restored.execute(
                    "select (select count(*) from school_student),count(*),sum(round(amount*100)) from school_entry"
                ).fetchone()
                self.stdout.write(
                    f"Verified restore: students, entries, signed paisa {metrics}"
                )
                if keep:
                    self.stdout.write(str(path))
