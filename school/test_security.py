import re
import pyotp
from django.test import TestCase, Client, override_settings
from django.core.management import call_command
from django.core import mail
from django.core.cache import cache
from mountain.settings import local_key
from .models import User, AccessState, AuthEvent


class Security(TestCase):
    @classmethod
    def setUpTestData(cls):
        from .testing import seed_fixture

        seed_fixture()

    def setUp(self):
        cache.clear()

    def test_accounts(self):
        admin = User.objects.get(username="admin")
        teacher = User.objects.get(username="teacher")
        self.client.force_login(admin)
        path = f"/accounts/{teacher.pk}/"
        other = Client()
        other.force_login(teacher)
        self.assertEqual(other.post(path, dict(roles="admin")).status_code, 403)
        self.client.post(
            path, dict(active="on", roles="teacher", temporary=local_key("test-issued"))
        )
        self.assertTrue(other.get("/desk/").url.startswith("/login/"))
        self.assertTrue(
            other.login(username="teacher", password=local_key("test-issued"))
        )
        self.assertRedirects(other.get("/desk/"), "/password/")
        self.client.post(path, dict(roles="teacher"))
        self.assertFalse(
            other.login(username="teacher", password=local_key("test-issued"))
        )

    def test_otp(self):
        key = pyotp.random_base32()
        AccessState.objects.update_or_create(
            user=User.objects.get(username="teacher"), defaults={"otp": key}
        )
        d = dict(username="teacher", password=local_key("demo-teacher"))
        self.assertEqual(self.client.post("/login/", d).status_code, 200)
        d["code"] = pyotp.TOTP(key).now()
        self.assertEqual(self.client.post("/login/", d).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.post("/login/", d).status_code, 200)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_reset(self):
        self.client.post("/reset/", dict(email="parent@example.invalid"))
        path = re.search(r"/recover/[^\s]+", mail.outbox[0].body).group()
        displayed = self.client.get(path).url
        new = local_key("test-reset")
        self.client.post(displayed, dict(new_password1=new, new_password2=new))
        self.assertTrue(self.client.login(username="parent", password=new))
        self.assertFalse(
            self.client.login(username="parent", password=local_key("demo-parent"))
        )

    def test_isolation(self):
        parent = User.objects.get(username="parent")
        self.client.force_login(parent)
        for path in [
            "/desk/2/",
            "/history/2/",
            "/desk/2/receipt/7/",
            "/accounts/",
            "/registry/",
            "/books/",
            "/roll/",
            "/personnel/",
        ]:
            self.assertIn(self.client.get(path).status_code, [403, 404])
        self.assertNotContains(self.client.get("/desk/?q=2&export=1"), "MM-2 ")

    def test_access_creation(self):
        self.client.force_login(User.objects.get(username="admin"))
        self.client.post("/accounts/", dict(username="sample"))
        created = User.objects.get(username="sample")
        self.assertFalse(created.is_active)
        self.assertFalse(created.has_usable_password())
        self.client.post(
            f"/accounts/{created.pk}/",
            dict(
                roles="student",
                student=5,
                active="on",
                temporary=local_key("test-issued"),
            ),
        )
        self.assertEqual(created.student.pk, 5)
        self.assertTrue(
            self.client.login(username="sample", password=local_key("test-issued"))
        )
        self.assertRedirects(self.client.get("/desk/5/"), "/password/")

    def test_manipulated_explanation(self):
        from .models import Attendance

        self.client.force_login(User.objects.get(username="parent"))
        other = (
            Attendance.objects.filter(present=False)
            .exclude(enrollment__student_id=1)
            .first()
        )
        self.client.post(
            "/desk/1/", dict(action="Absence", absence=other.pk, explanation="test")
        )
        other.refresh_from_db()
        self.assertFalse(other.explanation)
        for url in [
            "/history/2/",
            "/desk/2/receipt/3/?download=1",
            "/desk/2/?export=1",
        ]:
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_throttle(self):
        from .models import AttemptWindow

        for _ in range(20):
            self.assertEqual(
                self.client.post("/login/", dict(username="teacher")).status_code, 200
            )
        cache.clear()
        self.assertEqual(
            Client().post("/login/", dict(username="teacher")).status_code, 429
        )
        self.assertNotIn("127.0.0.1", AttemptWindow.objects.get().key)
        self.assertEqual(
            Client().post("/login/", REMOTE_ADDR="127.0.0.2").status_code, 200
        )

    @override_settings(SESSION_MAX_LIFETIME=0)
    def test_session_lifetime(self):
        self.client.force_login(User.objects.get(username="parent"))
        self.assertRedirects(self.client.get("/desk/"), "/login/")
        self.assertTrue(
            AuthEvent.objects.filter(event="Session expired or revoked").exists()
        )

    @override_settings(DEMO=False)
    def test_recovery_disabled(self):
        self.assertEqual(self.client.get("/reset/").status_code, 503)

    def test_invalid_object_routes_and_private_pages(self):
        self.client.force_login(User.objects.get(username="parent"))
        for url in (
            "/desk/0/",
            "/desk/9999999999999999999999/",
            "/desk/1/receipt/0/",
            "/page/0/",
        ):
            response = self.client.get(url)
            self.assertContains(response, "Page unavailable", status_code=404)
        self.assertIn("no-store", self.client.get("/desk/")["Cache-Control"])

    @override_settings(EMAIL_BACKEND="mountain.mail.PrivateMailbox")
    def test_mail_permissions(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path

        with TemporaryDirectory() as root:
            directory = Path(root) / "mail"
            with self.settings(EMAIL_FILE_PATH=directory):
                mail.send_mail("Synthetic", "Demo", None, ["demo@example.invalid"])
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(
                next(directory.glob("*.log")).stat().st_mode & 0o777, 0o600
            )

    @override_settings(DEMO=False)
    def test_demo_console_recovery_unavailable(self):
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("recover", "admin")
