"""Scheduler entry point. Publish only validated, owner-only snapshots."""

import os
from pathlib import Path
import subprocess
import tempfile
from django.conf import settings
from django.db import connection
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone


class Command(BaseCommand):
    def handle(self, **options):
        if connection.vendor == "sqlite":
            return call_command("verify_backup", keep=True, stdout=self.stdout)
        if connection.vendor != "postgresql":
            raise CommandError("Unsupported database")
        root = Path(settings.MEDIA_ROOT) / ".local-archives"
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if root.is_symlink() or root.stat().st_mode & 0o077:
            raise CommandError("Use a private archive directory")
        db = connection.settings_dict
        env = dict(
            os.environ,
            PGHOST=db["HOST"],
            PGPORT=str(db["PORT"]),
            PGUSER=db["USER"],
            PGPASSWORD=db["PASSWORD"],
            PGSSLMODE=db["OPTIONS"].get("sslmode", "disable"),
        )
        dest = root / timezone.now().strftime("%Y%m%dT%H%M%S%fZ.dump")
        with tempfile.NamedTemporaryFile(dir=root) as tmp:
            subprocess.run(
                ["pg_dump", "-Fc", "--no-password", "--dbname", db["NAME"]],
                stdout=tmp,
                env=env,
                check=True,
            )
            os.fsync(tmp.fileno())
            subprocess.run(
                ["pg_restore", "--list", tmp.name],
                stdout=subprocess.DEVNULL,
                env=env,
                check=True,
            )
            os.link(tmp.name, dest)
        self.stdout.write(str(dest))
