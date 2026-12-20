from django.core.management import call_command
from django.core.exceptions import ValidationError
from django.test import TestCase
from .models import Exam, Enrollment, Result, User


class Academics(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        seed_fixture()
        cls.exam = Exam.objects.get(pk=2)
        cls.exam.internal_max = 20
        cls.exam.practical_max = 10
        cls.exam.scale = {"0": "Practice", "75": "Strong"}
        cls.exam.save()
        cls.a, cls.b = Enrollment.objects.filter(room_id=1)[:2]

    def login(self, name):
        self.client.force_login(User.objects.get(username=name))

    def test_bulk(self):
        self.login("teacher")
        data = {
            f"{self.a.pk}-marks": 55,
            f"{self.a.pk}-internal": 15,
            f"{self.a.pk}-practical": 10,
            f"{self.b.pk}-marks": 71,
        }
        self.assertContains(self.client.post("/exams/2/", data), "component limits")
        self.assertFalse(self.exam.result_set.exists())
        data[f"{self.b.pk}-marks"] = 63
        self.assertEqual(self.client.post("/exams/2/", data).status_code, 302)
        self.client.post("/exams/2/", data)
        self.assertEqual(self.exam.result_set.count(), 2)
        result = self.exam.result_set.get(enrollment=self.a)
        self.assertEqual((result.marks, result.grade), (80, "Strong"))
        self.login("principal")
        self.assertNotContains(self.client.get("/exams/2/report/"), "Strong")
        for stage in ["Verified", "Approved", "Published"]:
            self.client.post(
                f"/review/{result.pk}/", {"stage": stage, "note": "checked"}
            )
        self.assertContains(self.client.get("/exams/2/report/"), "Strong")
        self.assertContains(
            self.client.get("/exams/2/admit/"),
            "Roll ",
            count=Enrollment.objects.filter(room_id=1).count(),
        )

    def test_scope(self):
        self.login("teacher")
        self.assertEqual(self.client.post("/exams/5/", {}).status_code, 404)
        self.assertEqual(self.client.get("/exams/2/report/").status_code, 403)
        self.assertNotContains(self.client.get("/exams/2/"), "Outstanding NPR")
        self.login("principal")
        self.assertContains(self.client.get("/exams/2/"), "Outstanding NPR")
        self.assertEqual(self.client.post("/exams/2/", {}).status_code, 403)
        for name in ["parent", "student", "accountant", "founder"]:
            self.login(name)
            self.assertEqual(self.client.get("/exams/2/").status_code, 403)

    def test_development(self):
        self.login("teacher")
        self.client.post(
            "/exams/2/",
            {
                f"{self.a.pk}-development": "Independent",
                f"{self.a.pk}-feedback": "Reads aloud",
            },
        )
        self.assertEqual(self.exam.result_set.get().grade, "Independent")

    def test_criteria(self):
        self.exam.scale = {"60": "B"}
        with self.assertRaises(ValidationError):
            self.exam.full_clean()
        self.exam.scale = {"0": "D"}
        self.exam.passing = 101
        with self.assertRaises(ValidationError):
            self.exam.full_clean()

    def test_comparison_only_published(self):
        result = Result.objects.create(enrollment=self.a, exam=self.exam, marks=50)
        self.client.force_login(self.a.student.guardian)
        path = f"/desk/{self.a.student_id}/"
        self.assertNotContains(self.client.get(path), "percentage points")
        result.approved = User.objects.get(username="principal")
        result.save()
        self.assertContains(self.client.get(path), "percentage points")

    def test_revision_and_rejection(self):
        r = Result.objects.get(enrollment=self.a)
        path = f"/review/{r.pk}/"
        old = r.marks
        self.login("teacher")
        self.assertEqual(
            self.client.post(path, dict(stage="Published", note="skip")).status_code,
            403,
        )
        for stage in ["Draft", "Submitted"]:
            self.assertEqual(
                self.client.post(
                    path, dict(stage=stage, marks=20, note="check")
                ).status_code,
                302,
            )
        self.login("principal")
        self.assertEqual(
            self.client.post(path, dict(stage="Published", note="skip")).status_code,
            403,
        )
        self.client.post(path, dict(stage="Rejected", note="wrong"))
        self.login("teacher")
        self.client.post(path, dict(stage="Submitted", marks=99, note="revised"))
        r.refresh_from_db()
        self.assertEqual(r.marks, old)
        self.login("principal")
        for stage in ["Verified", "Approved", "Published"]:
            self.assertEqual(
                self.client.post(path, dict(stage=stage, note="checked")).status_code,
                302,
            )
        r.refresh_from_db()
        self.assertEqual(r.marks, 99)
        self.assertEqual(r.reviewlog_set.first().data["marks"], old)
        self.login("parent")
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(
            self.client.get(f"/history/{self.a.student_id}/").status_code, 404
        )

    def test_clash(self):
        from datetime import time
        from .models import ClassSlot

        ClassSlot.objects.create(
            subject=self.exam.subject,
            start=time(9),
            end=time(10),
            date=self.exam.date,
            venue="Lab",
        )
        self.exam.start = time(9, 45)
        self.exam.end = time(11)
        with self.assertRaises(ValidationError):
            self.exam.full_clean()

    def test_annual_requires_every_published_terminal(self):
        from .progress import annual

        principal = User.objects.get(username="principal")
        self.assertIsNone(annual(self.a)["average"])
        for exam in Exam.objects.filter(subject__room=self.a.room):
            Result.objects.update_or_create(
                enrollment=self.a,
                exam=exam,
                defaults={"marks": 60, "approved": principal, "stage": "Published"},
            )
        self.assertEqual(annual(self.a)["decision"], "Eligible")
        self.assertEqual(annual(self.a)["average"], 60)
        self.a.result_set.filter(exam=self.exam).update(marks=20)
        self.assertEqual(annual(self.a)["decision"], "Review")
        self.a.result_set.filter(exam=self.exam).update(stage="Submitted")
        self.assertIsNone(annual(self.a)["average"])

    def test_timetable_omitted_start_and_pagination(self):
        from datetime import time

        self.exam.end = time(12)
        with self.assertRaises(ValidationError):
            self.exam.full_clean()
        self.login("principal")
        self.assertEqual(len(self.client.get("/exams/").context["exams"]), 24)
        self.assertEqual(len(self.client.get("/exams/?room=1").context["exams"]), 8)
        self.login("teacher")
        self.assertEqual(len(self.client.get("/exams/?room=2").context["exams"]), 0)

    def test_roster_fetches_rubrics_once(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from .models import Rubric

        Rubric.objects.create(name="Exploring", description="Attempts new activities")
        self.login("teacher")
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/exams/2/")
        self.assertContains(
            response,
            "Attempts new activities",
            count=Enrollment.objects.filter(room_id=1).count(),
        )
        self.assertEqual(
            sum('FROM "school_rubric"' in row["sql"] for row in queries), 1
        )
        self.assertNotContains(response, "Outstanding NPR")
