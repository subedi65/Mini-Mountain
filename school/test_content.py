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
