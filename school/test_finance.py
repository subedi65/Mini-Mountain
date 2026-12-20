from datetime import date
from decimal import Decimal as D
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.core.management import call_command
from django.utils import timezone
from .finance import bill, invoice, post, summarize, balances
from .models import Student, User, Entry, Fee, Close, Enrollment


class Finance(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        from unittest.mock import patch

        with patch(
            "school.billing_history.timezone.localdate", return_value=date(2026, 4, 1)
        ):
            seed_fixture()
        cls.actor = User.objects.get(username="accountant")
        cls.s = Student.objects.create(
            name="Test", guardian=User.objects.get(username="parent")
        )
        cls.f = Fee.objects.get(pk=1)
        with patch(
            "school.billing_history.timezone.localdate", return_value=date(2026, 4, 1)
        ):
            Enrollment.objects.create(student=cls.s, room=cls.f.room, roll=98)

    def put(self, kind, amount, ref, source=None):
        from .finance import review, Request

        task = post(self.actor, self.s, kind, D(amount), ref, "test", source)
        if isinstance(task, Request):
            review(
                User.objects.get(username="founder"), task.pk, "Approve", "Confirmed"
            )
        return task

    def test_schedule(self):
        self.f.starts = date(2027, 1, 1)
        self.f.ends = date(2027, 3, 31)
        self.f.interval = 2
        self.f.save()
        self.assertEqual(bill(self.actor, date(2026, 12, 1)), 0)
        n = bill(self.actor, date(2027, 1, 1))
        self.assertEqual(n, Enrollment.objects.filter(room=self.f.room).count())
        self.assertEqual(bill(self.actor, date(2027, 1, 20)), 0)
        self.assertEqual(bill(self.actor, date(2027, 2, 1)), 0)
        self.s.status = "Graduated"
        self.s.save()
        self.assertEqual(bill(self.actor, date(2027, 3, 1)), n - 1)
        self.assertEqual(bill(self.actor, date(2027, 5, 1)), 0)

    def test_aid_rounding_and_duplicate(self):
        self.s.scholarship = 15
        self.s.sibling = 10
        self.s.save()
        self.f.aid = True
        self.f.amount = D("100.02")
        item, created = invoice(self.actor, self.s, self.f, "2027-01")
        self.assertEqual(item.amount, D("75.02"))
        self.assertFalse(invoice(self.actor, self.s, self.f, "2027-01")[1])
        self.s.guardian = User.objects.create(username="solo")
        self.s.save()
        self.assertEqual(
            invoice(self.actor, self.s, self.f, "2027-02")[0].amount, D("85.02")
        )

    def test_partial_advance_duplicate(self):
        invoice(self.actor, self.s, self.f, "2027-01")
        self.put("Payment", "499.99", "cash1")
        self.assertEqual(balances()[self.s.pk], D("1000.01"))
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.put("Payment", "499.99", " CASH1 ")
        self.put("Payment", "1200", "cash2")
        self.assertEqual(self.s.balance(), D("-199.99"))
        self.assertNotIn(self.s.pk, balances())

    def test_deposits(self):
        item = self.put("Deposit received", "500", "dep")
        self.put("Deposit return", "350", "ret", item)
        self.assertEqual(self.s.held(), 150)
        self.assertEqual(self.s.balance(), 0)
        with self.assertRaises(ValueError):
            self.put("Deposit return", "150.01", "ret2", item)

    def test_refund(self):
        payment = self.put("Payment", "100", "pay")
        self.put("Refund", "80", "r1", payment)
        with self.assertRaises(ValueError):
            self.put("Refund", "21", "r2", payment)
        with self.assertRaises(ValueError):
            post(
                self.actor,
                Student.objects.first(),
                "Refund",
                D(10),
                "r3",
                "test",
                payment,
            )
        self.assertEqual(self.s.balance(), -20)

    def test_reversal(self):
        payment = self.put("Payment", "50", "pay")
        self.put("Reversal", "50", "rev", payment)
        with self.assertRaises(ValueError):
            self.put("Reversal", "50", "rev2", payment)
        self.assertEqual(summarize(self.s.entry_set.all())[1], 0)
        self.assertEqual(self.s.balance(), 0)

    def test_statement_close(self):
        self.client.force_login(self.actor)
        today = timezone.localdate()
        self.put("Payment", "500", "pay")
        post(self.actor, None, "Expense", D("23.15"), "exp", "paper")
        for period in [today.strftime("%Y-%m"), today.strftime("%Y")]:
            self.assertContains(
                self.client.get("/finance/", {"period": period}), "23.15"
            )
        expected = summarize(Entry.objects.filter(created__date=today))[1]
        self.client.post(
            "/finance/", dict(day=today, counted=expected - 1, note="Difference")
        )
        self.assertEqual(Close.objects.get().variance, -1)
        with self.assertRaises(ValueError):
            self.put("Payment", "1", "pay2")

    def test_roles(self):
        for name in [
            "student",
            "parent",
            "teacher",
            "principal",
            "admin",
            "founder",
            "accountant",
        ]:
            self.client.force_login(User.objects.get(username=name))
            self.assertEqual(
                self.client.get("/finance/").status_code,
                200 if name in ["admin", "accountant", "founder"] else 403,
            )
            if name != "accountant":
                self.assertEqual(self.client.post("/finance/").status_code, 403)

    def test_sign_constraints_and_immutability(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(IntegrityError), transaction.atomic():
            Entry.objects.create(
                student=self.s,
                kind="Payment",
                amount=10,
                reference="bad",
                note="bad",
                actor=self.actor,
            )
        item = self.put("Payment", "35", "PAY")
        with self.assertRaises(ValidationError):
            item.save()
        with self.assertRaises(ValidationError):
            Entry.objects.filter(pk=item.pk).update(amount=-100)
        with self.assertRaises(ValidationError):
            Entry.objects.filter(pk=item.pk).delete()
        self.assertEqual(self.s.balance(), -35)

    def test_billing_command_and_manual_collision(self):
        from io import StringIO

        self.f.starts = date(2027, 1, 1)
        self.f.save()
        invoice(self.actor, self.s, self.f, "2027-01")
        for i in range(2):
            call_command("bill", "--month", "2027-01", stdout=StringIO())
        self.assertEqual(self.s.entry_set.count(), 1)

    def test_receipt_permissions(self):
        self.client.force_login(self.actor)
        item = self.put("Payment", "40", "r4")
        url = f"/desk/{self.s.pk}/receipt/{item.pk}/"
        self.assertContains(self.client.get(url), "Payment receipt")
        self.client.force_login(User.objects.get(username="parent1"))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.s.guardian)
        self.assertContains(self.client.get(url), "40.00")
        self.assertEqual(
            self.client.post(f"/desk/{self.s.pk}/", {"action": "Record"}).status_code,
            403,
        )

    def test_full_aid(self):
        self.s.scholarship = 100
        self.s.save()
        self.f.aid = True
        self.assertEqual(invoice(self.actor, self.s, self.f, "2027-05")[0].amount, 0)

    def test_allocation_and_advance(self):
        from .ledger import settle

        a = invoice(self.actor, self.s, self.f, "2027-01")[0]
        b = invoice(self.actor, self.s, self.f, "2027-02")[0]
        post(self.actor, self.s, "Payment", D("1900"), "direct", "cash", targets=[b.pk])
        first, second, payment = settle(self.s.entry_set.order_by("pk"))
        self.assertEqual(payment.allocations, [(b.pk, 1500), (a.pk, 400)])
        self.assertEqual(first.remaining, 1100)
        self.put("Payment", "1200", "ahead")
        self.assertEqual(settle(self.s.entry_set.order_by("pk"))[-1].advance, 100)
        invoice(self.actor, self.s, self.f, "2027-03")
        self.assertEqual(settle(self.s.entry_set.order_by("pk"))[-1].remaining, 1400)

    def test_independent_decision(self):
        from .finance import review
        from django.core.exceptions import PermissionDenied

        payment = self.put("Payment", "70", "p")
        task = post(self.actor, self.s, "Refund", D(30), "back", "refund", payment)
        self.assertEqual(self.s.balance(), -70)
        with self.assertRaises(PermissionDenied):
            review(self.actor, task.pk, "Approve", "self")
        founder = User.objects.get(username="founder")
        review(founder, task.pk, "Approve", "verified")
        self.assertEqual(self.s.balance(), -40)
        with self.assertRaises(ValueError):
            review(founder, task.pk, "Approve", "again")

    def test_bs_and_rates(self):
        from .ledger import Rate
        from .locale import period_start

        self.f.bs = True
        self.f.save()
        Rate.objects.create(
            fee=self.f, effective=period_start("BS 2083-02"), amount=1600, reason="demo"
        )
        self.assertEqual(
            invoice(self.actor, self.s, self.f, "BS 2083-01")[0].amount, 1500
        )
        self.assertEqual(
            invoice(self.actor, self.s, self.f, "BS २०८३-०२")[0].amount, 1600
        )

    def test_books(self):
        from .ledger import totals

        trial = totals(Entry.objects.all())
        self.assertEqual(sum(a - b for a, b in trial.values()), 0)
        self.client.force_login(User.objects.get(username="founder"))
        self.assertContains(self.client.get("/books/"), "Trial balance")
        self.client.post("/books/", dict(decision="Close", reason="verified"))
        with self.assertRaises(ValueError):
            self.put("Payment", "10", "late")
        self.client.post("/books/", dict(decision="Reopen", reason="authorized"))
        self.put("Payment", "10", "late")

    def test_database_guards(self):
        from django.db import connection, DatabaseError

        for op in [
            "UPDATE school_entry SET amount=1 WHERE id=1",
            "DELETE FROM school_voucher WHERE entry_id=1",
            "DELETE FROM school_entry WHERE id=1",
        ]:
            with (
                self.assertRaises(DatabaseError),
                transaction.atomic(),
                connection.cursor() as cursor,
            ):
                cursor.execute(op)

    def test_changed_balance_rechecked_and_declined(self):
        from .finance import review
        from .models import Request

        founder = User.objects.get(username="founder")
        original = self.put("Payment", "300", "in")
        first = post(self.actor, self.s, "Refund", D(200), "r1", "review", original)
        second = post(self.actor, self.s, "Refund", D(200), "r2", "review", original)
        review(founder, first.pk, "Approve", "confirmed")
        with self.assertRaises(ValueError):
            review(founder, second.pk, "Approve", "confirmed")
        review(founder, second.pk, "Reject", "overpayment")
        self.assertFalse(Entry.objects.filter(reference="R2").exists())
        self.assertEqual(Request.objects.get(pk=second.pk).decision, "Reject")

    def test_posting_rolls_back_with_pair(self):
        from unittest.mock import patch

        with (
            patch("school.chart.pair", side_effect=ValueError("mapping failure")),
            self.assertRaises(ValueError),
        ):
            self.put("Payment", "54", "atomic")
        self.assertFalse(Entry.objects.filter(reference="ATOMIC").exists())

    def test_portal_review_and_targets(self):
        from .models import Request

        self.client.force_login(self.actor)
        path = f"/desk/{self.s.pk}/"
        self.client.post(
            path,
            dict(
                action="Record",
                kind="Payment",
                reference="foreign",
                targets=[1],
                amount=90,
                note="check",
            ),
        )
        self.assertFalse(self.s.entry_set.exists())
        self.client.post(
            path,
            dict(
                action="Record",
                kind="Discount",
                reference="aid2",
                amount=90,
                note="check",
            ),
        )
        task = Request.objects.get()
        self.assertFalse(self.s.entry_set.exists())
        self.assertEqual(
            self.client.post(
                "/books/", dict(task=task.pk, decision="Approve", reason="ok")
            ).status_code,
            403,
        )
        self.client.force_login(User.objects.get(username="founder"))
        self.client.post("/books/", dict(task=task.pk, decision="Approve", reason="ok"))
        self.assertEqual(self.s.balance(), -90)

    def test_history_before_and_after_transfer(self):
        from .models import BillingState
        from unittest.mock import patch

        self.f.aid = True
        self.f.starts = date(2026, 4, 1)
        self.f.save()
        with patch(
            "school.billing_history.timezone.localdate", return_value=date(2026, 5, 2)
        ):
            self.s.scholarship = 20
            self.s.sibling = 5
            self.s.save()
        with patch(
            "school.billing_history.timezone.localdate", return_value=date(2026, 8, 1)
        ):
            self.s.status = "Transferred"
            self.s.save()
        with self.assertRaises(ValueError):
            invoice(self.actor, self.s, self.f, "2026-03")
        bill(self.actor, date(2026, 5, 1))
        item = self.s.entry_set.get()
        self.assertEqual(item.amount, 1125)
        self.assertEqual(item.invoicebasis.sibling, 5)
        self.assertIsNotNone(item.invoicebasis.sibling_state)
        self.assertTrue(item.invoicebasis.scheduled)
        self.assertEqual(item.invoicebasis.state.effective, date(2026, 5, 2))
        self.assertEqual(invoice(self.actor, self.s, self.f, "2026-04")[0].amount, 1500)
        with self.assertRaises(ValueError):
            invoice(self.actor, self.s, self.f, "2026-09")
        self.assertEqual(BillingState.objects.filter(student=self.s).count(), 3)

    def test_old_bus_evidence_and_optional_fees(self):
        from io import StringIO
        from django.core.management.base import CommandError

        bus = Fee.objects.get(room=self.f.room, name="Bus")
        with self.assertRaises(ValueError):
            invoice(self.actor, self.s, bus, "2025-01")
        args = [
            "--enrollment",
            str(self.s.enrollment_set.get().pk),
            "--effective",
            "2025-01-01",
            "--status",
            "active",
            "--guardian",
            str(self.s.guardian_id),
            "--bus",
            "1",
            "--scholarship",
            "0",
            "--sibling",
            "0",
            "--reason",
            "demo roster",
        ]
        with self.assertRaises(CommandError):
            call_command(
                "record_eligibility", "--actor", "parent", *args, stdout=StringIO()
            )
        call_command("record_eligibility", "--actor", "admin", *args, stdout=StringIO())
        self.assertEqual(bill(self.actor, date(2025, 1, 1)), 0)
        item, _ = invoice(self.actor, self.s, bus, "2025-01")
        self.assertEqual(item.invoicebasis.state.bus_id, 1)
        with self.assertRaises(ValueError):
            invoice(self.actor, self.s, bus, "2026-05")

    def test_allocation_deltas_and_print(self):
        from .models import Allocation

        # SQLite SUM on NUMERIC values can accumulate binary floating point drift.
        def total(rows):
            return sum(rows.values_list("amount", flat=True), D(0))

        payment = self.put("Payment", "1700.10", "Advance")
        self.assertFalse(payment.uses.exists())
        a = invoice(self.actor, self.s, self.f, "2027-01")[0]
        b = invoice(self.actor, self.s, self.f, "2027-02")[0]
        self.assertEqual(
            list(payment.uses.order_by("pk").values_list("amount", flat=True)),
            [D(1500), D("200.10")],
        )
        self.put("Refund", "250.20", "Return", payment)
        self.assertEqual(total(payment.uses), D("1449.90"))
        self.put("Reversal", "1500", "void", a)
        self.assertEqual(total(a.settlements), 0)
        self.assertEqual(total(b.settlements), D("1449.90"))
        self.client.force_login(self.s.guardian)
        for suffix in ("", "?download=1"):
            page = self.client.get(f"/desk/{self.s.pk}/receipt/{payment.pk}/" + suffix)
            self.assertContains(page, "Allocation history")
            self.assertContains(page, "RETURN")
            self.assertContains(page, b.reference)
        self.assertTrue(Allocation.objects.filter(reconstructed=True).exists())

    def test_service_boundary_and_atomic_allocation(self):
        from django.core.exceptions import PermissionDenied
        from unittest.mock import patch

        payment = self.put("Payment", "10", "pay")
        task = post(self.actor, self.s, "Refund", D(10), "back", "review", payment)
        with self.assertRaises(PermissionDenied):
            post(
                self.actor,
                self.s,
                "Refund",
                D(10),
                "back",
                "review",
                payment,
                approval=task,
            )
        with self.assertRaises(PermissionDenied):
            post(self.s.guardian, self.s, "Payment", D("1"), "bad", "bad")
        with self.assertRaises(ValueError):
            self.put("Payment", "1.001", "precision")
        with (
            patch("school.billing_history.allocate", side_effect=ValueError("failure")),
            self.assertRaises(ValueError),
        ):
            self.put("Payment", "5", "roll back")
        self.assertEqual(self.s.entry_set.count(), 1)

    def test_new_guards(self):
        from django.db import connection, DatabaseError

        invoice(self.actor, self.s, self.f, "2027-01")
        for table in ("invoicebasis", "allocation", "billingstate"):
            with (
                self.assertRaises(DatabaseError),
                transaction.atomic(),
                connection.cursor() as cursor,
            ):
                cursor.execute(f"DELETE FROM school_{table}")
