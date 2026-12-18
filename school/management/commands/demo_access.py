from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.db import transaction
from school.models import User, AuthEvent
from school.security import ROLES
from mountain.settings import local_key


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **options):
        if not settings.DEMO:
            raise CommandError("Local demo only")
        path = settings.BASE_DIR / ".local-MM_PASSWORD"
        if not path.exists():
            return
        previous = path.read_text().strip()
        for user in User.objects.filter(username__in=ROLES):
            if user.check_password(previous):
                user.set_password(local_key("demo-" + user.username))
                user.email = user.username + "@example.invalid"
                user.save()
                AuthEvent.objects.create(
                    username=user.username, event="Individual demo credential issued"
                )
