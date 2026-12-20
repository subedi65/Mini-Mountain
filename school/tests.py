from django.test import TestCase, LiveServerTestCase, override_settings
from django.core.management import call_command
from django.core.cache import cache
from decimal import Decimal
from django.utils import timezone
from mountain.settings import local_key
from .models import *


class Workflow(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        seed_fixture()

    def login(self, name):
        self.client.force_login(User.objects.get(username=name))

    def test_cycle(self):
        self.assertEqual(Student.objects.count(), 1000)
        self.login("admin")
        data = dict(
            action="Register",
            name="Demo Pupil",
            guardian=User.objects.get(username="parent").pk,
            room=1,
            roll=88,
        )
        self.client.post("/desk/", data)
        self.client.post("/desk/", data)
        self.assertEqual(Student.objects.count(), 1001)
        s = Student.objects.last()
        path = f"/desk/{s.pk}/"
        for _ in range(2):
            self.client.post(
                path,
                dict(
                    action="Invoice",
                    fee=1,
                    month=timezone.localdate().strftime("%Y-%m"),
                ),
            )
        self.login("accountant")
        for _ in range(2):
            self.client.post(
                path,
                dict(
                    action="Record",
                    kind="Payment",
                    amount="100.75",
                    reference="TEST",
                    note="cash",
                ),
            )
        self.assertEqual(s.balance(), Decimal("1399.25"))
        receipt = path + f"receipt/{Entry.objects.last().pk}/"
        self.assertContains(self.client.get(receipt), "100.75")
        self.login("teacher")
        self.assertEqual(self.client.get(receipt).status_code, 403)
        self.assertEqual(self.client.get("/desk/1/").status_code, 404)
        self.client.post(
            path, dict(action="Attendance", date="2026-10-01", status="Present")
        )
        for exam, marks in [(5, 80), (1, 101), (1, 87)]:
            self.client.post(path, dict(action="Marks", exam=exam, marks=marks))
        r = Result.objects.get(enrollment__student=s)
        self.assertEqual(r.marks, 87)
        self.login("parent")
        self.assertNotContains(self.client.get(path), "87/100")
        self.assertEqual(self.client.get("/desk/2/").status_code, 404)
        self.assertEqual(
            self.client.post(path, {"action": f"Publish {r.pk}"}).status_code, 403
        )
        self.login("principal")
        for stage in ["Verified", "Approved", "Published"]:
            self.client.post(f"/review/{r.pk}/", {"stage": stage, "note": "checked"})
        self.login("parent")
        response = self.client.get(path)
        for value in ["Present", "87/100", "1399.25"]:
            self.assertContains(response, value)
        self.login("admin")
        self.client.post(path, dict(action="Promote", room=2, roll=89))
        self.assertEqual(s.enrollment_set.count(), 2)
        self.assertEqual(s.balance(), Decimal("1399.25"))
        self.login("founder")
        self.assertContains(self.client.get("/desk/"), "1001")

    def test_public(self):
        self.assertEqual(self.client.get("/desk/").status_code, 302)
        self.client.post("/page/3/", dict(name="Demo", level="UKG", guardian="Sample"))
        self.assertEqual(Application.objects.count(), 1)
        self.login("student")
        self.assertEqual(self.client.get("/desk/2/").status_code, 404)
        self.assertContains(self.client.get("/desk/1/"), "Report card")

    def test_office(self):
        self.login("admin")
        for module in [
            "stock",
            "staffday",
            "leave",
            "page",
            "exam",
            "fee",
            "application",
        ]:
            self.assertEqual(
                self.client.get(f"/manage/school/{module}/").status_code, 200
            )
        self.login("teacher")
        self.client.post(
            "/desk/",
            dict(
                action="Lesson",
                subject=1,
                kind="Homework",
                date="2026-12-01",
                name="Reading",
                body="Book club",
            ),
        )
        self.client.post(
            "/desk/", dict(action="Leave", date="2026-12-01", reason="Travel")
        )
        self.assertEqual(Leave.objects.count(), 1)
        self.client.post("/desk/21/", dict(action="Message", body="Demo note"))
        self.login("parent21")
        self.assertNotContains(self.client.get("/desk/22/"), "Book club")
        self.login("parent20")
        response = self.client.get("/desk/21/")
        self.assertContains(response, "Book club")
        self.assertContains(response, "Demo note")
