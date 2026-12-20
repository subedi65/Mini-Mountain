import csv
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, IntegrityError
from school.models import Student, Room, Enrollment, User


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("file")

    @transaction.atomic
    def handle(self, file, **options):
        with open(file, encoding="utf-8-sig", newline="") as source:
            return str(import_rows(source))


@transaction.atomic
def import_rows(source):
    count = 0
    rows = csv.DictReader(source, strict=True)
    if rows.fieldnames != ["name", "guardian", "room_id", "roll"]:
        raise CommandError("Expected name,guardian,room_id,roll")
    for i, row in enumerate(rows, 2):
        try:
            name = row["name"].strip()
            if (
                None in row
                or not name
                or name[0] in "=+-@＝＋－＠\t"
                or not name.isprintable()
                or len(name) > 100
                or not 1 <= int(row["roll"]) <= 32767
            ):
                raise ValueError()
            if not 0 < int(row["room_id"]) < 2**63:
                raise ValueError()
            parent = User.objects.get(
                username=row["guardian"], groups__name="parent", is_active=True
            )
            room = Room.objects.get(pk=int(row["room_id"]))
            student = Student.objects.create(name=name, guardian=parent)
            Enrollment.objects.create(student=student, room=room, roll=row["roll"])
        except (
            ValueError,
            TypeError,
            AttributeError,
            OverflowError,
            User.DoesNotExist,
            Room.DoesNotExist,
            IntegrityError,
        ):
            raise CommandError(f"Invalid or duplicate row {i}. Import rolled back.")
        count += 1
    if not count:
        raise CommandError("Include at least one pupil.")
    return count
