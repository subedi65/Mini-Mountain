from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch
from io import StringIO
from django.test import TestCase
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import transaction, DatabaseError, connection
from django.utils import timezone
from .testing import seed_fixture
from .admissions import DOCUMENTS
from .models import (
    User,
    Student,
    Application,
    Admission,
    AdmissionEvent,
    StaffProfile,
    Room,
    Exam,
    Result,
    TermExam,
    Domain,
    Preparation,
    Enrollment,
    Weekday,
    CalendarException,
    Attendance,
    Fee,
    Entry,
    Schedule,
    ServicePeriod,
    Close,
    StatementGroup,
    Account,
    Stock,
    StockEvent,
    Loan,
    Crew,
    VehicleDeadline,
    Stationery,
    Portrait,
)
from .ledger import is_closed
from .finance import invoice, bill, post, balances
from .registry import STAFF_HEADER
from .progress import annual


class OfficeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_fixture()
        cls.today = timezone.localdate()
        cls.cash = User.objects.get(username="accountant")
        cls.pupil = Student.objects.get(pk=21)
        cls.room = Room.objects.get(pk=1)
        cls.enroll = cls.pupil.enrollment_set.get()

    def login(self, role):
        self.client.force_login(User.objects.get(username=role))

    def applicant(self, name="Demo One"):
        self.client.post(
            "/page/3/", dict(name=name, level="Nursery", guardian="Demo Parent")
        )
        return f"/admissions/{Application.objects.latest('pk').pk}/"

    def approve(self, url):
        return self.client.post(
            url, dict(documents=DOCUMENTS, note="Verified", decision="Approved")
        )

    def test_checklist_decisions_and_duplicate(self):
        self.login("admin")
        a = self.applicant()
        self.assertContains(
            self.client.post(a, dict(decision="Approved", note="Check")), "checklist"
        )
        self.client.post(a, dict(decision="Reviewing", note="Review"))
        self.assertEqual(self.approve(a).status_code, 302)
        b = self.applicant("demo  ONE")
        self.assertContains(self.approve(b), "already approved")
        self.client.post(b, dict(decision="Rejected", note="Duplicate"))
        self.assertContains(self.client.get(b), "Rejected")
        self.assertContains(self.client.get("/admissions/?stage=Approved"), "Demo One")
        self.assertContains(self.client.get(a), "Print form")
        self.assertEqual(AdmissionEvent.objects.count(), 3)

    def test_atomic_conversion_and_retry(self):
        self.login("admin")
        a = self.applicant()
        self.approve(a)
        data = dict(
            room=1,
            roll=self.enroll.roll,
            guardian="demo.new",
            create="on",
            confirm="on",
        )
        self.assertContains(self.client.post(a, data), "Nothing saved")
        self.assertFalse(User.objects.filter(username="demo.new").exists())
        data["roll"] = 212
        with patch("school.admissions.invoice", side_effect=ValueError("Closed")):
            self.assertContains(self.client.post(a, data), "Closed")
        self.assertFalse(Student.objects.filter(name="Demo One").exists())
        self.assertEqual(self.client.post(a, data).status_code, 302)
        self.client.post(a, data)
        record = Admission.objects.get()
        self.assertFalse(record.student.guardian.has_usable_password())
        self.assertEqual(record.invoice.amount, 800)
        self.assertEqual(record.invoice.student, record.student)
        self.assertEqual(record.student.enrollment_set.get().roll, 212)
        self.assertEqual(record.student.guardian.groups.get().name, "parent")
        call_command("check_journal", stdout=StringIO())

    def test_existing_parent_and_inbox_scope(self):
        a = self.applicant()
        for role in (
            "accountant",
            "founder",
            "teacher",
            "principal",
            "parent",
            "student",
        ):
            self.login(role)
            self.assertEqual(self.approve(a).status_code, 403)
            self.assertEqual(
                self.client.get("/registry/?export=staff").status_code, 403
            )
        self.login("admin")
        self.approve(a)
        data = dict(room=1, roll=210, confirm="on")
        self.assertContains(
            self.client.post(a, dict(data, guardian="teacher")), "active parent"
        )
        self.client.post(a, dict(data, guardian="parent"))
        self.assertEqual(Admission.objects.get().student.guardian.username, "parent")
        other = Application.objects.create(
            name="Contact", category="Contact", level="Demo", guardian="Demo"
        )
        self.assertEqual(self.client.get(f"/admissions/{other.pk}/").status_code, 404)

    def test_staff_csv(self):
        self.login("admin")

        def upload(rows):
            content = (",".join(STAFF_HEADER) + "\n" + rows).encode()
            return self.client.post(
                "/registry/",
                dict(kind="staff", roster=SimpleUploadedFile("staff.csv", content)),
            )

        row = "teacher,Demo,Teacher,2026-01-01,Fixed,,1200.50\n"
        for invalid in (
            row,
            "parent,Demo,Staff,,,,0",
            "admin,=2+2,Clerk,,,,1",
            "admin,Demo,Clerk,2025-01-01,,2024-01-01,-2",
        ):
            self.assertEqual(upload(row + invalid).status_code, 200)
            self.assertFalse(StaffProfile.objects.exists())
        self.assertEqual(upload(row).status_code, 302)
        self.assertContains(self.client.get("/registry/?export=staff"), "1200.50")

    def test_draft_and_domain_publication(self):
        self.login("teacher")
        domain = Domain.objects.create(name="Language")
        key = str(self.enroll.pk) + "-"
        payload = {
            key + "development": "Developing",
            key + "feedback": "Reads",
            key + f"domain_{domain.pk}": "Independent",
            "save_as": "Draft",
        }
        self.assertEqual(self.client.post("/exams/2/", payload).status_code, 302)
        result = Result.objects.get(exam_id=2)
        self.assertEqual(result.stage, "Draft")
        path = f"/review/{result.pk}/"
        self.login("principal")
        self.assertEqual(
            self.client.post(path, dict(stage="Approved", note="no")).status_code, 403
        )
        self.assertNotContains(self.client.get("/exams/2/report/"), "Language ·")
        self.login("teacher")
        submission = {k[len(key) :]: v for k, v in payload.items() if k.startswith(key)}
        self.assertEqual(
            self.client.post(
                path, dict(submission, stage="Submitted", note="done")
            ).status_code,
            302,
        )
        self.login("principal")
        for stage in ("Verified", "Approved", "Published"):
            self.assertEqual(
                self.client.post(path, dict(stage=stage, note="checked")).status_code,
                302,
            )
        self.assertContains(
            self.client.get("/exams/2/report/"), "Language · Independent"
        )
        self.assertContains(self.client.get("/history/21/"), "Language")

    def test_permanent_terms_and_practice(self):
        self.assertEqual(TermExam.objects.count(), Exam.objects.count())
        principal = User.objects.get(username="principal")
        for exam in Exam.objects.filter(subject__room=self.room):
            Result.objects.update_or_create(
                enrollment=self.enroll,
                exam=exam,
                defaults=dict(marks=55, stage="Published", approved=principal),
            )
        Exam.objects.filter(pk=2).update(name="Local caption")
        self.assertEqual(annual(self.enroll)["decision"], "Eligible")
        for grade, track in [("8", "BLE"), ("10", "SEE")]:
            pupil = Enrollment.objects.filter(room__name=grade + " A").first()
            practice = Preparation(
                enrollment=pupil,
                date=self.today,
                track=track,
                subject="English",
                notes="Retake practice",
            )
            practice.full_clean()
            practice.save()
            practice.enrollment = self.enroll
            with self.assertRaises(ValidationError):
                practice.full_clean()
            self.client.force_login(pupil.student.guardian)
            self.assertContains(
                self.client.get(f"/desk/{pupil.student_id}/"), "Retake practice"
            )

    def test_calendar_and_exception(self):
        self.login("teacher")
        day = date(2028, 1, 12)
        Weekday.objects.create(weekday=day.weekday(), working=False)
        path = f"/roll/?room=1&day={day}"
        self.client.post(path, {str(self.enroll.pk): "Present"})
        self.assertFalse(Attendance.objects.filter(date=day).exists())
        exam = Exam.objects.get(pk=2)
        exam.date = day
        with self.assertRaises(ValidationError):
            exam.full_clean()
        CalendarException.objects.create(day=day, working=True, reason="Makeup")
        self.client.post(path, {str(self.enroll.pk): "Present"})
        self.assertTrue(Attendance.objects.filter(date=day).exists())

    def test_grade_jump_independent_exception(self):
        path = "/desk/21/"
        data = dict(action="Promote", room=7, roll=310)
        permit = dict(action="Authorize", destination=7, note="Transfer test")
        self.login("admin")
        self.assertContains(self.client.post(path, data), "authorize this progression")
        self.assertEqual(self.client.post(path, permit).status_code, 403)
        self.login("principal")
        self.assertEqual(self.client.post(path, permit).status_code, 302)
        self.login("admin")
        self.assertEqual(self.client.post(path, data).status_code, 302)
        self.assertEqual(self.pupil.enrollment_set.get(current=True).room_id, 7)
        self.assertTrue(self.enroll.result_set.exists())

    def test_immutable_schedules_and_activity_period(self):
        fee = Fee.objects.get(room=self.room, name="Dance")
        first = date(self.today.year + 1, 1, 1)
        end = first.replace(month=2)
        schedule = Schedule(fee=fee, effective=first, starts=first, reason="Activity")
        schedule.full_clean()
        schedule.save()
        Schedule.objects.create(fee=fee, effective=end, reason="Pause")
        period = first.strftime("%Y-%m")
        with self.assertRaises(ValueError):
            invoice(self.cash, self.pupil, fee, period)
        self.assertEqual(bill(self.cash, first), 0)
        service = ServicePeriod.objects.create(
            student=self.pupil, fee=fee, starts=first, ends=end, reason="Term"
        )
        self.assertEqual(bill(self.cash, end), 0)
        self.assertEqual(bill(self.cash, first), 1)
        self.assertFalse(invoice(self.cash, self.pupil, fee, period)[1])
        with self.assertRaises(ValidationError):
            ServicePeriod(
                student=self.pupil, fee=fee, starts=first, ends=end, reason="Duplicate"
            ).full_clean()
        with (
            self.assertRaises(DatabaseError),
            transaction.atomic(),
            connection.cursor() as cur,
        ):
            cur.execute("DELETE FROM school_serviceperiod WHERE id=%s", [service.pk])

    def test_billing_worker_resume(self):
        from .finance import _charge

        Fee.objects.filter(pk=2).update(starts=self.today)
        before = Entry.objects.count()
        with (
            patch("school.management.commands.billing_worker.close_old_connections"),
            patch(
                "school.finance._charge", side_effect=DatabaseError("interrupted")
            ) as attempt,
            patch(
                "school.management.commands.billing_worker.sleep",
                side_effect=[None, KeyboardInterrupt],
            ),
            self.assertRaises(KeyboardInterrupt),
        ):
            call_command("billing_worker", stdout=StringIO(), stderr=StringIO())
        self.assertEqual(attempt.call_count, 2)
        self.assertEqual(Entry.objects.count(), before)

        def interrupted(*args):
            _charge(*args)
            raise KeyboardInterrupt

        with (
            patch("school.finance._charge", side_effect=interrupted),
            self.assertRaises(KeyboardInterrupt),
        ):
            bill(self.cash, self.today, scheduled=True)
        self.assertEqual(Entry.objects.count(), before)
        call_command("bill", scheduled=True, stdout=StringIO())
        self.assertEqual(
            Entry.objects.count() - before, self.room.enrollment_set.count()
        )
        self.assertEqual(bill(self.cash, self.today, scheduled=True), 0)

    def test_duplicate_and_as_of(self):
        self.login("accountant")
        data = dict(
            action="Record",
            amount="12.23",
            kind="Payment",
            note="Test",
            reference="Double-1",
        )
        self.client.post("/desk/21/", data)
        data["reference"] = "Double-2"
        self.assertContains(self.client.post("/desk/21/", data), "Possible duplicate")
        self.assertEqual(
            self.client.post("/desk/21/", dict(data, confirm_repeat="on")).status_code,
            302,
        )
        self.assertEqual(
            Entry.objects.filter(reference__startswith="DOUBLE-").count(), 2
        )
        self.assertEqual(balances(as_of=self.today - timedelta(days=1)), {})
        self.assertContains(self.client.get("/finance/?export=due"), "As of")
        self.login("founder")
        self.assertEqual(self.client.get("/finance/?export=due").status_code, 403)
        self.assertEqual(self.client.get("/finance/?as_of=bad").status_code, 400)

    def test_close_review(self):
        StatementGroup.objects.create(
            account=Account.objects.first(), heading="Cash display"
        )
        post(self.cash, self.pupil, "Payment", Decimal("100.12"), "closing", "Received")
        self.login("founder")
        period = self.today.strftime("%Y-%m")
        data = dict(decision="Close", reason="reviewed")
        self.assertContains(self.client.get("/books/"), "Cash display")
        self.client.post("/books/", data)
        self.assertFalse(is_closed(period))
        Close.objects.create(
            actor=self.cash, day=self.today, counted=99, expected=100, note="Short"
        )
        self.client.post("/books/", data)
        self.assertFalse(is_closed(period))
        self.client.post("/books/", dict(data, acknowledge="on"))
        self.assertTrue(is_closed(period))

    def test_custody_count_and_over_return(self):
        item = Stock.objects.create(
            name="Desk", asset_code="D01", category="Equipment", available=5
        )
        holder = User.objects.get(username="teacher")
        data = dict(
            action="custody",
            asset=item.pk,
            operation="Assign",
            holder=holder.pk,
            units=3,
            note="Lab",
        )
        self.login("accountant")
        self.assertEqual(self.client.post("/inventory/", data).status_code, 403)
        self.login("admin")
        self.assertEqual(self.client.post("/inventory/", data).status_code, 302)
        self.assertContains(
            self.client.post("/inventory/", dict(data, units=4, operation="Release")),
            "only units held",
        )
        self.assertEqual(
            self.client.post(
                "/inventory/", dict(data, units=1, operation="Release")
            ).status_code,
            302,
        )
        self.client.post(
            "/inventory/", dict(data, operation="Count", units=0, holder="")
        )
        item.refresh_from_db()
        self.assertEqual(item.available, 0)
        self.assertEqual(StockEvent.objects.get(kind="Count").before, 3)
        self.assertContains(self.client.get("/inventory/"), "teacher × 2")

    def test_private_documents_and_overdue(self):
        Stationery.objects.create(header="Demo Header", footer="Demo Footer")
        pupil = Student.objects.get(pk=1)
        Portrait.objects.create(student=pupil, design="Ochre")
        book = Stock.objects.create(
            name="Overdue sample", asset_code="B01", category="Book"
        )
        loan = Loan.objects.create(
            copy=book,
            student=pupil,
            lent=self.today - timedelta(days=10),
            due=self.today - timedelta(days=1),
        )
        self.login("parent")
        self.assertContains(self.client.get("/desk/"), book.name)
        self.assertContains(self.client.get("/desk/1/"), "#ae641d")
        self.assertContains(self.client.get("/desk/1/"), "Demo Footer")
        self.assertNotContains(self.client.get("/"), "Demo Footer")
        self.client.force_login(self.pupil.guardian)
        self.assertNotContains(self.client.get("/desk/"), book.name)
        loan.returned = self.today
        loan.save()
        self.login("student")
        self.assertNotContains(self.client.get("/desk/"), book.name)

    def test_crew_reminders(self):
        Crew.objects.create(bus_id=1, role="Assistant", name="Demo Helper")
        VehicleDeadline.objects.create(bus_id=1, kind="Insurance", due=self.today)
        VehicleDeadline.objects.create(
            bus_id=1, kind="Permit", due=self.today + timedelta(days=45)
        )
        self.login("principal")
        page = self.client.get("/transport/?q=1")
        self.assertContains(page, "Demo Helper")
        self.assertContains(page, "Insurance")
        self.assertNotContains(page, "Permit")

    def test_scoped_portal_search(self):
        def find(text):
            return self.client.get("/search/", dict(q=text))

        self.assertEqual(find("English").status_code, 302)
        for role in (
            "parent",
            "student",
            "founder",
            "teacher",
            "admin",
            "principal",
            "accountant",
        ):
            self.login(role)
            self.assertEqual(
                "/desk/1/" in find("MM-१").content.decode(),
                role not in ("teacher", "founder"),
            )
            self.assertEqual(
                "/desk/21/" in find("MM-२१").content.decode(),
                role in ("teacher", "admin", "principal", "accountant"),
            )
            self.assertEqual(
                "/exams/" in find("English").content.decode(),
                role in ("teacher", "admin", "principal"),
            )
            self.assertEqual(
                "/receipt/" in find("I-1-Tuition-").content.decode(),
                role not in ("founder", "teacher"),
            )
        self.login("teacher")
        self.assertNotContains(find("Mathematics"), "/exams/")
        self.assertContains(find("absent-test-word"), "No matches")
        self.login("admin")
        self.assertContains(
            self.client.get("/assets/school.css"), "prefers-color-scheme"
        )
        self.assertIn("public", self.client.get("/assets/school.css")["Cache-Control"])
        self.assertIn("no-store", find("English")["Cache-Control"])

    def test_replay_aging_at_cutoff(self):
        from .finance import aged_balances

        pupil = Student.objects.create(name="Example", guardian=self.pupil.guardian)
        now = timezone.now()
        for n, days in enumerate((91, 90, 60, 30), 1):
            with patch(
                "django.utils.timezone.now", return_value=now - timedelta(days=days)
            ):
                post(
                    self.cash,
                    pupil,
                    "Debit",
                    Decimal("25.32"),
                    f"AGE-{n}",
                    "School day",
                )
        post(self.cash, pupil, "Payment", Decimal("30.50"), "AGE-CASH", "Partial")
        prior = aged_balances(self.today - timedelta(days=1))
        # Yesterday the 91-day charge was exactly 90 days old.
        self.assertEqual(
            prior[pupil.pk], [Decimal("25.32"), Decimal("25.32"), Decimal("50.64"), 0]
        )
        current = aged_balances(self.today)
        self.assertEqual(
            current[pupil.pk], [Decimal("25.32"), Decimal("25.32"), Decimal("20.14"), 0]
        )
        self.assertEqual(
            {pk: sum(value) for pk, value in current.items()},
            balances(as_of=self.today),
        )
        self.login("founder")
        report = self.client.get("/finance/", dict(as_of=self.today))
        self.assertContains(report, "Days since posting")
        self.assertNotContains(report, "Example")

    def test_bus_opt_in_calendar(self):
        pupil = Student.objects.get(pk=21)
        self.assertIsNotNone(pupil.bus_id)
        fee = Fee.objects.get(name="Bus", room=self.room)
        day = date(self.today.year + 1, 1, 1)
        Schedule.objects.create(
            fee=fee, effective=day, starts=day, optional=True, reason="Opt in"
        )
        ServicePeriod.objects.create(
            student=pupil,
            fee=fee,
            starts=day,
            ends=day.replace(day=31),
            reason="January",
        )
        self.assertEqual(bill(self.cash, day), 1)
        self.assertEqual(bill(self.cash, day.replace(month=2)), 0)
        with self.assertRaises(ValueError):
            invoice(self.cash, pupil, fee, f"{day.year}-02")
        pupil.bus = None
        pupil.save()
        self.assertEqual(bill(self.cash, day), 0)
