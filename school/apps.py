from django.apps import AppConfig


class SchoolConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "school"

    def ready(self):
        from . import billing_history, terms
        from django.db.models.signals import post_migrate

        post_migrate.connect(grant_office, sender=self)


def grant_office(**kwargs):
    from django.contrib.auth.models import Group, Permission

    from .security import ROLES

    for role in ROLES:
        Group.objects.get_or_create(name=role)
    group, _ = Group.objects.get_or_create(name="admin")
    for name in [
        "termexam",
        "weekday",
        "calendarexception",
        "domain",
        "schedule",
        "serviceperiod",
        "statementgroup",
        "crew",
        "vehicledeadline",
        "stationery",
        "portrait",
        "fee",
        "exam",
        "room",
        "subject",
        "stock",
        "staffday",
        "bus",
        "page",
        "application",
        "leave",
        "branding",
        "account",
        "rate",
        "book",
        "stop",
        "rubric",
        "preparation",
        "classslot",
        "guardianlink",
    ]:
        group.permissions.add(
            *Permission.objects.filter(
                content_type__app_label="school", content_type__model=name
            ).exclude(codename__startswith="delete")
        )


from contextvars import ContextVar
from django.db.backends.signals import connection_created
from django.dispatch import receiver

resetting = ContextVar("resetting", default=False)


@receiver(connection_created)
def protect_sqlite(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "mm_whole_demo_reset", 0, lambda: int(resetting.get())
        )
