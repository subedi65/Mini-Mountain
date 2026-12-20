from django.test import TestCase
from django.core.management import call_command
from .models import *


class Office(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        seed_fixture()

    def login(self, name):
        self.client.force_login(User.objects.get(username=name))

    def test_roll(self):
        self.login("teacher")
        path = "/roll/?room=1&day=2026-10-01"
        self.assertEqual(self.client.get("/roll/?room=2").status_code, 404)
        e = Enrollment.objects.filter(room_id=1).first()
        self.client.post(path, {str(e.pk): "Late"})
        self.client.post(path, {str(e.pk): "Absent"})
        self.assertTrue(Attendance.objects.get(enrollment=e, date="2026-10-01").present)
        self.client.post(path, {str(e.pk): "Absent", "reason": "Confirmed"})
        self.assertEqual(RollChange.objects.count(), 2)
        self.assertContains(self.client.get(path + "&period=2026-10"), "Confirmed")
        self.login("parent")
        self.assertEqual(self.client.get(path + "&export=1").status_code, 403)
        self.assertEqual(self.client.get("/history/2/").status_code, 404)
        self.assertEqual(self.client.get("/personnel/").status_code, 403)

    def test_payroll(self):
        staff = StaffProfile.objects.create(
            user=User.objects.get(username="teacher"),
            display_name="Test",
            position="Teacher",
            salary=1000,
        )
        self.login("accountant")
        for i in range(2):
            self.client.post(
                "/personnel/",
                dict(staff=staff.pk, month="2026-10", allowance="5.25", deduction=2),
            )
        self.assertEqual(str(Payslip.objects.get().entry.amount), "1003.25")
        self.login("teacher")
        self.assertContains(self.client.get("/personnel/"), "1003.25")

    def test_transport(self):
        self.login("admin")
        bus = Bus.objects.create(name="Test", route="Demo", capacity=1)
        for pk in [1, 2]:
            self.client.post(
                f"/desk/{pk}/",
                dict(action="Update", bus=bus.id, status="Active", run=1),
            )
        self.assertEqual(bus.student_set.count(), 1)
        self.login("accountant")
        for i in range(2):
            self.client.post(
                "/transport/",
                dict(
                    bus=bus.pk,
                    day="2026-10-01",
                    kind="Fuel",
                    distance=100,
                    litres=20,
                    amount=300,
                    reference="fuel",
                ),
            )
        self.assertEqual(TransportLog.objects.count(), 1)
        self.assertContains(
            self.client.get(f"/transport/?q={bus.pk}&period=2026"), "5.00 km/L"
        )
        self.login("student")
        self.assertEqual(self.client.get("/transport/?export=1").status_code, 403)

    def test_loans(self):
        self.login("admin")
        copy = Stock.objects.create(name="Reading", asset_code="T1", category="Book")
        for i in range(2):
            self.client.post(
                "/library/", dict(copy=copy.pk, student=1, due="2035-01-01")
            )
        loan = Loan.objects.get()
        self.client.post("/library/", dict(loan=loan.pk, action="Renew"))
        self.client.post("/library/", dict(loan=loan.pk, action="Return"))
        loan.refresh_from_db()
        self.assertEqual(loan.renewed, 1)
        self.assertTrue(loan.returned)

    def test_inventory(self):
        self.login("accountant")
        item = Stock.objects.create(name="Paper", asset_code="T2", category="Equipment")
        data = dict(
            item=item.pk,
            kind="Purchase",
            quantity=8,
            reason="Restock",
            day="2026-10-01",
        )
        for i in range(2):
            self.client.post("/inventory/", dict(data, amount=120, reference="buy"))
        self.client.post("/inventory/", dict(data, kind="Issue", quantity=9))
        self.client.post("/inventory/", dict(data, kind="Issue", quantity=4))
        item.refresh_from_db()
        self.assertEqual(item.available, 4)
        self.assertEqual(Movement.objects.count(), 2)

    def test_transport_rejects_bad_run_and_orphan_stop(self):
        from datetime import time

        self.login("admin")
        for run in ("0", "32768", "-1"):
            self.assertEqual(
                self.client.get("/transport/", dict(run=run)).status_code, 400
            )
        stop = Stop.objects.create(
            bus=Bus.objects.first(), name="Sample", pickup=time(7)
        )
        response = self.client.post(
            "/desk/1/", dict(action="Update", stop=stop.pk, status="Active")
        )
        self.assertContains(response, "Choose a bus for this pickup point.")
        self.assertIsNone(Student.objects.get(pk=1).stop_id)
