from django.apps import apps
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.color import no_style
from django.db import connection


def seed_fixture():
    # PostgreSQL sequence advancement survives TestCase rollbacks. Only touch
    # the isolated test database before loading the ID-based demo scenarios.
    if connection.vendor == "postgresql":
        if (
            not connection.settings_dict["NAME"].startswith("test_")
            or User.objects.exists()
        ):
            raise RuntimeError("Expected empty test database")
        models = [User, *apps.get_app_config("school").get_models()]
        with connection.cursor() as cursor:
            for sql in connection.ops.sequence_reset_sql(no_style(), models):
                cursor.execute(sql)
    call_command("seed")
    if connection.vendor == "postgresql":
        # Autovacuum cannot see this class's uncommitted fixture. Previous
        # classes roll back thousands of rows in the same disposable database.
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE")
