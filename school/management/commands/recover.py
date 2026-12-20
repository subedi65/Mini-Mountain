from getpass import getpass
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from school.security import state
from school.models import User, AuthEvent


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, username, **options):
        if not settings.DEMO:
            raise CommandError("Local demonstration recovery only.")
        user = User.objects.get(username=username, groups__name="admin")
        value = getpass("New temporary credential: ")
        if value != getpass("Repeat credential: "):
            raise CommandError("Mismatch")
        validate_password(value, user)
        user.set_password(value)
        user.is_active = True
        user.save()
        profile = state(user)
        profile.otp = ""
        profile.temporary = True
        profile.epoch += 1
        profile.save()
        AuthEvent.objects.create(username=username, event="Local console recovery")
