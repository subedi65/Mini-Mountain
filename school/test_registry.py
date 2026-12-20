from django.test import TestCase
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import Student, StaffProfile, User, Result, Enrollment


class Registry(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        seed_fixture()

    def setUp(self):
        self.client.force_login(User.objects.get(username="admin"))

    def upload(self, body):
        return self.client.post(
            "/registry/",
            {
                "roster": SimpleUploadedFile(
                    "demo.csv", ("name,guardian,room_id,roll\n" + body).encode()
                )
            },
        )

    def test_rollback(self):
        for row in [
            "=bad,parent,1,91",
            "Demo,student,1,91",
            "Demo,parent,1,90",
            "Demo,parent,999,91",
            "Demo,parent,1,-1",
            "Demo,parent,1,abc",
        ]:
            self.assertEqual(self.upload("First,parent,1,90\n" + row).status_code, 200)
            self.assertEqual(Student.objects.count(), 1000)

    def test_upload_export(self):
        self.assertEqual(
            self.upload("First,parent,1,90\nSecond,parent,1,91").status_code, 302
        )
        self.assertEqual(Student.objects.count(), 1002)
        Student.objects.filter(pk=1).update(name="=unsafe")
        data = self.client.get("/desk/?export=1").content.decode()
        self.assertIn("'=unsafe", data)
        self.assertIn("First,Active,1,90,parent", data)

    def test_profile(self):
        teacher = User.objects.get(username="teacher")
        path = f"/registry/{teacher.pk}/"
        self.assertContains(self.client.get(path), "Teaching assignments")
        self.client.post(path, {"position": "Teacher", "display_name": "Demo"})
        self.assertEqual(StaffProfile.objects.get().display_name, "Demo")
        self.client.force_login(teacher)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.upload("First,parent,1,90").status_code, 403)

    def test_graduation_history(self):
        self.client.post("/desk/1/", {"action": "Update", "status": "Graduated"})
        self.assertEqual(Student.objects.get(pk=1).status, "Graduated")
        self.assertEqual(Result.objects.filter(enrollment__student_id=1).count(), 1)
        self.assertContains(self.client.get("/desk/1/"), "Print certificate")

    def test_locale(self):
        response = self.client.post("/language/", {"next": "/page/3/"}, follow=True)
        self.assertContains(response, "भर्ना")
        self.assertContains(response, "काल्पनिक विवरण")
        self.assertContains(self.client.get("/desk/"), "ड्यासबोर्ड")
        self.assertRedirects(
            self.client.post("/language/", {"next": "https://example.invalid"}), "/"
        )

    def test_dates(self):
        from .locale import SchoolDate
        from .templatetags.labels import bs
        from django.core.exceptions import ValidationError

        field = SchoolDate()
        day = field.clean("BS २०८३-०१-०१")
        self.assertEqual(bs(day), "2083-01-01 BS")
        for invalid in ["BS 9999-12-40", "BS 2083-02-99", "bad", "BS 2083-00-01"]:
            with self.assertRaises(ValidationError):
                field.clean(invalid)

    def test_progression_retains_prior_session(self):
        from .models import Room, BillingState

        new = Room.objects.create(name="2 A", session="2084")
        current = Enrollment.objects.get(student_id=1, current=True)
        self.client.post("/desk/1/", dict(action="Promote", room=new.pk, roll=1))
        current.refresh_from_db()
        self.assertFalse(current.current)
        self.assertEqual(current.result_set.count(), 1)
        self.assertEqual(
            BillingState.objects.filter(student_id=1).last().enrollment.room, new
        )
        self.client.post("/desk/1/", dict(action="Promote", room=2, roll=98))
        self.assertEqual(Enrollment.objects.filter(student_id=1).count(), 2)
        self.client.post("/desk/1/", dict(action="Update", status="Graduated"))
        target = Room.objects.create(name="3 A", session="2085")
        self.client.post("/desk/1/", dict(action="Promote", room=target.pk, roll=1))
        self.assertFalse(Enrollment.objects.filter(room=target).exists())
        self.assertContains(self.client.get("/history/1/"), "First Terminal")

    def test_empty_or_oversize_id_import(self):
        for row in ("", "Pupil,parent,999999999999999999999,10"):
            self.assertEqual(self.upload(row).status_code, 200)
        self.assertEqual(Student.objects.count(), 1000)

    def test_directory_scoping_and_paging(self):
        view = self.client.get("/desk/", dict(q="MM-२१", status="Active"))
        self.assertEqual([row.pk for row in view.context["rows"]], [21])
        page = self.client.get("/desk/", dict(sort="id", p=2))
        self.assertEqual(page.context["rows"][0].pk, 16)
        self.assertContains(page, "Clear filters")
        self.assertContains(
            self.client.get("/desk/?status=Graduated"), "No matching students"
        )
        self.client.force_login(User.objects.get(username="teacher"))
        self.assertContains(self.client.get("/desk/?q=MM-1"), "No matching students")
        self.assertEqual(self.client.get("/desk/?q=MM-21").context["rows"][0].pk, 21)
        self.client.force_login(User.objects.get(username="founder"))
        self.assertNotContains(
            self.client.get("/desk/?q=MM-1&export=1"), 'id="directory"'
        )

    def test_register_by_parent_username(self):
        data = dict(name="Sample", action="Register", room=1, roll=89)
        self.client.post("/desk/", dict(data, guardian="teacher"))
        self.assertFalse(Student.objects.filter(name="Sample").exists())
        self.client.post("/desk/", dict(data, guardian="parent"))
        self.assertEqual(Student.objects.get(name="Sample").guardian.username, "parent")
