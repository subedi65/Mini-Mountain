import os
from random import Random
from datetime import date, timedelta
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import Group, Permission
from django.db import transaction
from mountain.settings import local_key
from school.models import *


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **options):
        if os.getenv("MM_ENV", "demo") != "demo" or User.objects.exists():
            raise CommandError("Requires empty demo database")
        rng = Random(42)
        users = {}
        for role in "admin founder principal accountant teacher parent student".split():
            group = Group.objects.get_or_create(name=role)[0]
            u = User.objects.create_user(
                role,
                password=local_key("demo-" + role),
                email=role + "@example.invalid",
                is_staff=role == "admin",
            )
            u.groups.add(group)
            users[role] = u
            if role == "admin":
                group.permissions.add(
                    *Permission.objects.filter(
                        content_type__app_label="school",
                        content_type__model__in=[
                            "page",
                            "application",
                            "fee",
                            "room",
                            "exam",
                            "subject",
                            "bus",
                        ],
                    ).exclude(codename__startswith="delete")
                )

        def profile(role, i):
            u = User.objects.create_user(f"{role}{i}", first_name=f"Demo {role} {i}")
            u.groups.add(Group.objects.get(name=role))
            return u

        teachers = [users["teacher"]] + [profile("teacher", i) for i in range(35)]
        buses = [
            Bus.objects.create(name=f"Bus {i}", route=r)
            for i, r in enumerate(["Pine loop", "River loop"], 1)
        ]
        rooms = []
        for level in ["Nursery", "LKG", "UKG"] + [str(i) for i in range(1, 11)]:
            for section in "AB":
                room = Room.objects.create(name=f"{level} {section}", session="2083")
                rooms.append(room)
                for name, amount in zip(
                    [
                        "Tuition",
                        "Admission",
                        "Deposit",
                        "Bus",
                        "Computer",
                        "Dance",
                        "Singing",
                        "Exam",
                    ],
                    [1500, 800, 500, 400, 250, 200, 200, 300],
                ):
                    Fee.objects.create(room=room, name=name, amount=amount)
                for name in ["English", "Mathematics"]:
                    subject = Subject.objects.create(
                        room=room,
                        name=name,
                        teacher=teachers[
                            len(rooms) - 1
                            if name == "English"
                            else 26 + len(rooms) % 10
                        ],
                    )
                    for j, term in enumerate(["First", "Second", "Third", "Final"]):
                        Exam.objects.create(
                            name=term + " Terminal",
                            subject=subject,
                            date=date(2026, 7, 1)
                            + timedelta(days=90 * j + (name == "Mathematics")),
                        )
        entries, days, results = [], [], []
        exams = {
            room.pk: Exam.objects.filter(subject__room=room).first() for room in rooms
        }
        for i in range(1000):
            room = rooms[(i + 6) % 26]
            name = (
                rng.choice("Asha Milan Tara Suman Nima Kiran Riya Anil".split())
                + " "
                + rng.choice("Rai Lama Shah Thapa Gurung".split())
                + f" · {i + 1}"
            )
            s = Student.objects.create(
                name=name,
                guardian=profile("parent", i) if i else users["parent"],
                account=None if i else users["student"],
                bus=buses[i % 2] if i % 3 else None,
            )
            e = Enrollment.objects.create(student=s, room=room, roll=i // 26 + 1)
            for d in range(5):
                days.append(
                    Attendance(
                        enrollment=e,
                        date=date(2026, 6, 7 + d),
                        present=rng.random() > 0.1,
                    )
                )
            results.append(
                Result(
                    enrollment=e,
                    exam=exams[room.pk],
                    marks=rng.randint(35, 99),
                    approved=users["principal"],
                    stage="Published",
                    feedback="Practising independent reading",
                )
            )

            def post(kind, amount, ref):
                entries.append(
                    Entry(
                        student=s,
                        kind=kind,
                        amount=amount,
                        reference=ref,
                        note="Synthetic opening records",
                        actor=users["accountant"],
                    )
                )

            for month in ["2026-06", "2026-07"]:
                post("Invoice", 1500, f"I-{s.pk}-Tuition-{month}")
            if i % 3 != 2:
                post("Payment", -1500 if i % 3 else -3000, f"S-{i}")
            if i % 10 == 1:
                post("Scholarship", -300, f"A-{i}")
            if i % 7 == 0:
                post("Deposit", 500, f"D-{i}")
        for model, rows in [(Entry, entries), (Attendance, days), (Result, results)]:
            model.objects.bulk_create(rows)
        from school.chart import opening
        from django.apps import apps

        opening(apps)
        from school.billing_history import opening as settlements

        settlements(apps)
        for line in """News & announcements|Family reading morning • Bring a favourite story to the library on 12 February.
Academic programs|Nursery, LKG and UKG explore language through play. Classes 1–10 combine literacy, mathematics, science and creative projects.
Admissions|Choose a class and submit a fictional enquiry below. The demo office reviews submissions locally.
About the school|A demonstration of an English secondary school community in Bharadashi-06, Jhapa, Nepal.
School history|A verified school timeline is awaiting school input.
Founder’s message|Sample theme for a future message • Learning begins with curiosity.
Principal’s message|Sample theme • Reading together at home and school.
Faculty & staff|Explore a fictional team of 36 educators and four leadership and office roles in the demo.
Facilities|Sample facilities include a reading room, computer lab and two bus routes.
School activities|Story circle • Pair older readers with younger learners for a weekly storytelling session.
Holidays & calendar|Sample calendar • First terminal begins 1 July 2026. Holiday dates await confirmation.
Photo & video gallery|Media placeholders • Classroom photographs and video tours await permission.
Achievements|No verified achievements submitted.
Contact|Bharadashi-06, Jhapa, Nepal • office@example.invalid""".splitlines():
            name, body = line.split("|")
            Page.objects.create(name=name, body=body, published=True)
        from importlib import import_module

        import_module("school.migrations.0007_demo_ne").populate(Page)
