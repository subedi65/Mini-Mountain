from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from datetime import time, timedelta
from django.utils import timezone
from school.models import (
    User,
    Student,
    GuardianLink,
    Branding,
    Page,
    Book,
    Stock,
    Loan,
    Movement,
    StaffProfile,
    StaffDay,
    Lesson,
    Subject,
    Stop,
    Bus,
    Preparation,
    Enrollment,
    Mutex,
    Audit,
    Message,
)
from school.access import employees


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **options):
        if (
            not settings.DEMO
            or not Student.objects.filter(pk=1, name__endswith="· 1").exists()
        ):
            raise CommandError("Synthetic demo database required.")
        call_command("demo_access")
        marker, created = Mutex.objects.get_or_create(name="pilot-demo-v1")
        if not created:
            return
        today = timezone.localdate()
        admin = User.objects.get(username="admin")
        parent = User.objects.get(username="parent")
        GuardianLink.objects.get_or_create(
            student_id=21, parent=parent, defaults={"relationship": "Demo co-guardian"}
        )
        if not Branding.objects.exists():
            Branding.objects.create(
                name="Mini Mountain",
                description="Independent synthetic English secondary school prototype · Jhapa",
            )
        for kind, title, body, ne, body_ne, offset in [
            (
                "Notice",
                "Reading partners",
                "Demo · Bring a favourite story to the library.",
                "पठन साथी",
                "नमुना · मनपर्ने कथा पुस्तकालयमा ल्याउनुहोस्।",
                0,
            ),
            (
                "Event",
                "Family learning day",
                "Demo · Join the classroom open morning.",
                "परिवार सिकाइ दिवस",
                "नमुना · अभिभावकलाई कक्षामा स्वागत छ।",
                7,
            ),
            (
                "Holiday",
                "Sample school break",
                "Demo only · No classes on this date.",
                "नमुना विद्यालय बिदा",
                "नमुना मितिमा कक्षा सञ्चालन हुनेछैन।",
                14,
            ),
        ]:
            Page.objects.create(
                kind=kind,
                name=title,
                body=body,
                name_ne=ne,
                body_ne=body_ne,
                published=True,
                event_date=today + timedelta(days=offset) if offset else None,
            )
        for i, bus in enumerate(Bus.objects.order_by("pk"), 1):
            if not bus.registration:
                bus.registration = f"DEMO-{i}"
                bus.driver = f"Demo driver {i}"
                bus.assistant = f"Demo assistant {i}"
                bus.save()
            stops = [
                Stop.objects.create(
                    bus=bus, name=f"Demo stop {j + 1}", pickup=time(7, 15 * j)
                )
                for j in range(3)
            ]
            pupils = list(bus.student_set.order_by("pk"))
            for j, pupil in enumerate(pupils):
                pupil.run = 1 + j // bus.capacity
                pupil.stop = stops[j % 3]
            Student.objects.bulk_update(pupils, ["run", "stop"])
        for i, person in enumerate(employees()):
            StaffProfile.objects.get_or_create(
                user=person,
                defaults=dict(
                    display_name=person.first_name or "Demo " + person.username,
                    position=person.groups.first().name,
                    salary=20000 + i * 100,
                    contract="Synthetic appointment",
                ),
            )
            StaffDay.objects.get_or_create(
                staff=person, date=today, defaults={"status": "Present"}
            )
        for i, title in enumerate(
            ["River stories", "A pocket of stars", "Counting clouds"]
        ):
            book = Book.objects.create(
                name=title, author="Demo author", subject="Reading"
            )
            for j in range(3):
                copy = Stock.objects.create(
                    name=title, title=book, category="Book", asset_code=f"DEMO-B{i}{j}"
                )
                if j == 0:
                    Loan.objects.create(
                        copy=copy,
                        student_id=1 + i,
                        lent=today - timedelta(days=10),
                        due=today + timedelta(days=i - 1),
                    )
        for i, title in enumerate(["Art sets", "Classroom globes", "Reading mats"]):
            item = Stock.objects.create(
                name=title,
                category="Equipment",
                department="Teaching",
                asset_code=f"DEMO-E{i}",
                available=10,
            )
            Movement.objects.create(
                actor=admin,
                item=item,
                day=today,
                kind="Increase",
                quantity=10,
                reason="Demo opening count",
            )
        Lesson.objects.create(
            name="Story journal",
            subject=Subject.objects.first(),
            kind="Homework",
            date=today,
            body="Demo · Write or draw your favourite character.",
        )
        Message.objects.create(
            enrollment=Enrollment.objects.get(student_id=21, current=True),
            sender=User.objects.get(username="teacher"),
            body="Demo · Welcome to our reading group.",
        )
        for grade, track in [("8", "BLE"), ("10", "SEE")]:
            enrollment = Enrollment.objects.filter(room__name=grade + " A").first()
            Preparation.objects.create(
                enrollment=enrollment,
                track=track,
                subject="English",
                date=today,
                notes="Demo practice · review comprehension",
            )
        Audit.objects.create(
            actor=admin, action="Synthetic Phase 3 demonstration records added"
        )
