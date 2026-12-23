from io import BytesIO
from django.test import TestCase
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from PIL import Image
from .content import clean_image
from .models import User, Page, Student, Application


class Content(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        seed_fixture()
        call_command("pilot_demo")

    def test_draft(self):
        raw = BytesIO()
        Image.new("RGB", (16, 16)).save(raw, "PNG")
        photo = clean_image(
            SimpleUploadedFile("x.png", raw.getvalue() + b"x-test-trailer")
        )
        self.assertNotIn(b"x-test-trailer", photo)
        p = Page.objects.create(
            name="Private draft", body="demo", photo=photo, alt="demo"
        )
        self.assertNotContains(self.client.get("/"), "Private draft")
        for kind in ("photo", "page"):
            self.assertEqual(self.client.get(f"/{kind}/{p.pk}/").status_code, 404)
        p.published = True
        p.save()
        self.assertEqual(self.client.get(f"/photo/{p.pk}/").content, photo)
        for data in [b"<svg/>", b"bad", b"0" * 2200000]:
            with self.assertRaises(ValidationError):
                clean_image(SimpleUploadedFile("demo.jpg", data))

    def test_reject_tiff_with_jpeg_label(self):
        data = BytesIO()
        Image.new("RGB", (8, 8)).save(data, "TIFF")
        with self.assertRaises(ValidationError):
            clean_image(
                SimpleUploadedFile(
                    "photo.jpg", data.getvalue(), content_type="image/jpeg"
                )
            )

    def test_contact(self):
        data = dict(name="Demo", inquiry="Question", email="anonymous@example.invalid")
        self.client.post("/page/14/", data)
        self.assertEqual(Application.objects.get().category, "Contact")
        self.client.post("/page/14/", dict(data, email="not-an-email"))
        self.assertEqual(Application.objects.count(), 1)

    def test_family(self):
        call_command("pilot_demo")
        self.assertEqual(Student.objects.count(), 1000)
        self.client.force_login(User.objects.get(username="parent"))
        self.assertContains(
            self.client.get("/desk/21/"), "Welcome to our reading group"
        )
        self.assertEqual(self.client.get("/history/21/").status_code, 200)
        self.assertEqual(self.client.get("/history/2/").status_code, 404)
        self.client.force_login(User.objects.get(username="student"))
        self.assertEqual(self.client.get("/desk/21/").status_code, 404)

    def test_inbox_and_editor(self):
        self.client.force_login(User.objects.get(username="admin"))
        response = self.client.post(
            "/manage/school/page/add/",
            {
                "kind": "Gallery",
                "album": "Demo",
                "body": "Photo",
                "name": "Gallery item",
                "alt": "Demo picture",
                "upload": SimpleUploadedFile("demo.jpg", b"<svg/>"),
            },
        )
        self.assertContains(response, "Upload a valid JPEG or PNG.")
        self.assertFalse(Page.objects.filter(name="Gallery item").exists())
        response = self.client.post(
            "/manage/school/page/add/",
            {
                "kind": "Notice",
                "name": "Test news",
                "body": "Details",
                "published": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get("/"), "Test news")
        self.client.post(
            "/page/14/",
            dict(name="Demo", inquiry="Question", email="test@example.invalid"),
        )
        applicant = Application.objects.last()
        response = self.client.post(
            f"/manage/school/application/{applicant.pk}/change/",
            dict(status="Responded", response="Demo response"),
        )
        self.assertEqual(response.status_code, 302)
        from django.core import mail

        self.assertEqual(len(mail.outbox), 1)

    def test_headcounts_and_edited_copy(self):
        from .models import Bus

        self.assertEqual(
            self.client.get("/").context["figures"],
            dict(pupils=1000, classes=26, teachers=36),
        )
        User.objects.filter(username="teacher").update(is_active=False)
        self.assertEqual(self.client.get("/page/8/").context["figures"]["teachers"], 35)
        self.assertNotContains(self.client.get("/page/8/"), "36 educators")
        Bus.objects.create(name="Sample", route="Sample")
        self.assertContains(
            self.client.get("/page/9/"), "<strong>3</strong> School buses"
        )
        Page.objects.filter(pk=9).update(body="New facilities text")
        self.assertContains(self.client.get("/page/9/"), "New facilities text")

    def test_family_summary_queries_and_leave(self):
        from django.test.utils import CaptureQueriesContext
        from django.db import connection
        from .dashboard import family_overview

        users = User.objects.in_bulk(["student", "parent"], field_name="username")
        counts = []
        for name in ["student", "parent"]:
            with CaptureQueriesContext(connection) as queries:
                cards = family_overview(users[name])
                for card in cards:
                    card["child"].balance()
            counts.append(len(queries))
        self.assertEqual(counts[0], counts[1])
        self.client.force_login(users["student"])
        self.client.post(
            "/desk/1/", dict(action="RequestLeave", date="2027-01-20", reason="Sample")
        )
        self.assertContains(self.client.get("/desk/1/"), "Pending")
        self.assertEqual(
            self.client.post(
                "/desk/", dict(action="Leave", date="2027-01-20", reason="Sample")
            ).status_code,
            403,
        )
