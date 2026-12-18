from django.test import TestCase
from django.core.management import call_command
from .models import *


class Office(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed")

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
