"""Restore a trusted local snapshot to a new private database, never in-place."""

from pathlib import Path
from contextlib import closing
from datetime import datetime
import sqlite3
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("snapshot")

    def handle(self, snapshot, **options):
        source = Path(snapshot).resolve()
        if (
            not settings.DEMO
            or not source.is_file()
            or source.parent != settings.BASE_DIR
            or not source.name.startswith(".local-backup-")
        ):
            raise CommandError("Choose a local demo snapshot.")
        dest = settings.BASE_DIR / (
            ".local-restored-" + datetime.now().strftime("%Y%m%d%H%M%S%f") + ".sqlite3"
        )
        dest.touch(mode=0o600, exist_ok=False)
        with (
            closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db,
            closing(sqlite3.connect(dest)) as target,
        ):
            db.backup(target)
            if (
                target.execute("pragma integrity_check").fetchall() != [("ok",)]
                or target.execute("pragma foreign_key_check").fetchall()
            ):
                raise CommandError("Restored copy failed validation.")
            count = target.execute("select count(*) from school_entry").fetchone()[0]
        self.stdout.write(f"Restored {count} postings to {dest}")
