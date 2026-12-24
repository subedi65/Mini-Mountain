"""Opt-in file-backed test. Each concurrent writer uses its own DB connection."""

import time, statistics
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from decimal import Decimal
from django.db import connections, connection, IntegrityError
from django.utils import timezone
from django.test import Client, TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.core.management import call_command
from .models import User, Entry, Student, Result, Fee, Enrollment
from .finance import post, bill
from .testing import seed_fixture


class Pilot(TransactionTestCase):
    # The deterministic fixture uses documented student, class and exam IDs.
    reset_sequences = True

    def test_concurrency(self):
        self.assertNotIn(
            "memory", str(connection.settings_dict["NAME"]), "Run with MM_DISK_TESTS=1"
        )
        seed_fixture()
        call_command("pilot_demo")
        cashier = User.objects.get(username="accountant")
        student = Student.objects.get(pk=21)

        def race(functions):
            barrier = Barrier(len(functions))

            def run(fn):
                try:
                    barrier.wait(timeout=10)
                    return fn()
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(len(functions)) as pool:
                return list(pool.map(run, functions))

        def pay():
            try:
                post(cashier, student, "Payment", Decimal("107.52"), "race", "cash")
                return 1
            except IntegrityError:
                return 0

        self.assertEqual(sum(race([pay, pay])), 1)
        self.assertEqual(Entry.objects.filter(reference="RACE").count(), 1)

        def session(role):
            client = Client()
            client.force_login(User.objects.get(username=role))
            return client

        def marks(client):
            return lambda: (
                client.post(
                    "/desk/21/", dict(action="Marks", exam=2, marks=48)
                ).status_code
            )

        self.assertEqual(
            sorted(race([marks(session("teacher")), marks(session("teacher"))])),
            [200, 302],
        )
        self.assertEqual(
            Result.objects.filter(exam_id=2, enrollment__student=student).count(), 1
        )
        day = timezone.localdate()
        Fee.objects.filter(pk=1).update(starts=day)

        def scheduled():
            return bill(cashier, day, scheduled=True)

        self.assertEqual(
            sorted(race([scheduled, scheduled])),
            [0, Enrollment.objects.filter(room_id=1).count()],
        )
        from .finance import review

        original = Entry.objects.get(reference="RACE")
        founder = User.objects.get(username="founder")
        tasks = [
            post(
                cashier,
                student,
                "Refund",
                Decimal("75"),
                f"partial-{i}",
                "check",
                original,
            )
            for i in range(2)
        ]

        def decide(task):
            try:
                review(founder, task.pk, "Approve", "checked")
                return 1
            except ValueError:
                return 0

        self.assertEqual(sum(race([lambda t=t: decide(t) for t in tasks])), 1)
        self.assertEqual(original.adjustments.get().amount, Decimal("75"))
        call_command("check_journal")
        users = [
            "parent",
            "student",
            "teacher",
            "principal",
            "accountant",
            "founder",
            "admin",
        ]
        clients = [session(name) for name in users]

        def timed(client, path="/desk/"):
            start = time.perf_counter()
            response = client.get(path)
            self.assertEqual(response.status_code, 200)
            return round(1000 * (time.perf_counter() - start), 1)

        for name, client in zip(users, clients):
            with CaptureQueriesContext(connection) as queries:
                timed(client)
            print(
                name,
                "queries",
                len(queries),
                "median ms",
                statistics.median(timed(client) for _ in range(3)),
            )
        for i in range(3):
            print(
                "Parallel dashboard ms", race([lambda c=c: timed(c) for c in clients])
            )

        routes = [
            "/desk/21/",
            "/desk/1/",
            "/exams/2/",
            "/roll/",
            "/finance/",
            "/books/",
            "/admissions/",
        ]

        def simulate(index):
            paths = ["/desk/", routes[index], "/search/?q=MM-1"]
            return [timed(clients[index], paths[i % len(paths)]) for i in range(90)]

        start = time.perf_counter()
        runs = race([lambda i=i: simulate(i) for i in range(len(clients))])
        elapsed = time.perf_counter() - start
        samples = sorted(ms for run in runs for ms in run)
        print(
            "Sustained mixed GETs",
            len(samples),
            "elapsed seconds",
            round(elapsed, 2),
            "requests/s",
            round(len(samples) / elapsed, 1),
            "median/p95/max ms",
            statistics.median(samples),
            samples[(len(samples) * 95 + 99) // 100 - 1],
            samples[-1],
        )
