from django.conf import settings
from django.core.management.base import CommandError
from django.core.management.commands.flush import Command as DjangoFlush
from django.db import connections
from school.apps import resetting


class Command(DjangoFlush):
    def handle(self, **options):
        db = connections[options["database"]]
        if (
            not settings.DEMO
            or str(db.settings_dict["NAME"]) == str(settings.BASE_DIR / "db.sqlite3")
            and not resetting.get()
        ):
            raise CommandError(
                "Use the guarded reset_demo command for the local fixture."
            )
        token = resetting.set(True)
        try:
            return super().handle(**options)
        finally:
            resetting.reset(token)
