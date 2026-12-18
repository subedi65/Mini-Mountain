from datetime import date
from django.core.management.base import BaseCommand
from django.utils import timezone
from school.finance import bill
from school.models import User


class Command(BaseCommand):
    help = "Run recurring billing for the current Kathmandu month or --month YYYY-MM"

    def add_arguments(self, parser):
        parser.add_argument("--scheduled", action="store_true")
        parser.add_argument(
            "--month", type=lambda value: date.fromisoformat(value + "-01")
        )

    def handle(self, month, **options):
        actor = User.objects.get(username="accountant", groups__name="accountant")
        self.stdout.write(
            f"{bill(actor, month or timezone.localdate(), scheduled=options['scheduled'])} invoices created"
        )
