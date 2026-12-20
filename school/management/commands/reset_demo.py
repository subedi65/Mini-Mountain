import os
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.contrib.auth.models import User
from mountain.settings import BASE_DIR
from school.models import Student


class Command(BaseCommand):
    def handle(self, **options):
        if (
            os.getenv("MM_ENV") != "demo"
            or connection.settings_dict["NAME"] != BASE_DIR / "db.sqlite3"
            or not User.objects.filter(username="parent").exists()
            or not Student.objects.filter(pk=1, name__endswith="· 1").exists()
        ):
            raise CommandError("Only available on the local demo with MM_ENV=demo")
        from datetime import datetime
        import sqlite3

        path = BASE_DIR / (".local-backup-" + datetime.now().strftime("%Y%m%d%H%M%S%f"))
        path.touch(mode=0o600, exist_ok=False)
        with sqlite3.connect(path) as backup:
            connection.connection.backup(backup)
        connection.close()
        from school.apps import resetting

        token = resetting.set(True)
        try:
            call_command("flush", interactive=False)
        finally:
            resetting.reset(token)
        call_command("seed")
        from importlib import import_module
        from django.apps import apps

        import_module("school.migrations.0003_office").permissions(apps, None)
        call_command("pilot_demo")
        self.stdout.write(f"Backup: {path}")
