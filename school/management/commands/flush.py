from django.conf import settings
from django.core.management.base import CommandError
from django.core.management.commands.flush import Command as DjangoFlush
from django.db import connections
from school.apps import resetting


class Command(DjangoFlush):
    def handle(self, **options):
        db = connections[options["database"]]
        name = str(db.settings_dict["NAME"])
        testing = (
            db.vendor == "sqlite"
            and (
                "mode=memory" in name
                or name.endswith(".sqlite3")
                and name == db.settings_dict["TEST"]["NAME"]
            )
        ) or (db.vendor == "postgresql" and name.startswith("test_"))
        if not settings.DEMO or not (testing or resetting.get()):
            raise CommandError(
                "Use the guarded reset_demo command for the local fixture."
            )
        token = resetting.set(True)
        try:
            return super().handle(**options)
        finally:
            resetting.reset(token)
