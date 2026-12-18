"""Optional local scheduler. No operating system service is installed."""

from time import sleep
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import close_old_connections, DatabaseError


class Command(BaseCommand):
    def handle(self, **options):
        last = None
        while True:
            today = timezone.localdate()
            if last != today:
                close_old_connections()
                try:
                    call_command("bill", scheduled=True)
                    last = today
                except (ValueError, DatabaseError):
                    self.stderr.write("Billing deferred. Retrying in one minute.")
            sleep(60)
