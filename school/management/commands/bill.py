from school.locale import period_start
from django.core.management.base import BaseCommand
from django.utils import timezone
from school.finance import bill
from school.models import User


class Command(BaseCommand):
    help = "Run recurring billing for the current Kathmandu month or --month YYYY-MM"

    def add_arguments(self, parser):
        parser.add_argument("--scheduled", action="store_true")
        parser.add_argument("--month")

    def handle(self, month, **options):
        from django.core.management.base import CommandError

        if month and options["scheduled"]:
            raise CommandError("Scheduled mode always uses today.")
        calendar = month.strip().upper().startswith("BS ") if month else None
        try:
            day = period_start(month) if month else timezone.localdate()
        except ValueError as error:
            raise CommandError(str(error))
        actor = User.objects.get(username="accountant", groups__name="accountant")
        self.stdout.write(
            f"{bill(actor, day, calendar=calendar, scheduled=options['scheduled'])} invoices created"
        )
