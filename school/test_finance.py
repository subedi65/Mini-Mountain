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
        call_command("seed")
        cls.actor = User.objects.get(username="accountant")
        cls.s = Student.objects.create(
            name="Test", guardian=User.objects.get(username="parent")
        )
        cls.f = Fee.objects.get(pk=1)
        Enrollment.objects.create(student=cls.s, room=cls.f.room, roll=98)

    def put(self, kind, amount, ref, source=None):
        return post(self.actor, self.s, kind, D(amount), ref, "test", source)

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
        self.f.aid = True
        self.f.amount = D("100.02")
        item, created = invoice(self.actor, self.s, self.f, "2027-01")
        self.assertEqual(item.amount, D("75.02"))
        self.assertFalse(invoice(self.actor, self.s, self.f, "2027-01")[1])
        self.s.guardian = User.objects.create(username="solo")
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
