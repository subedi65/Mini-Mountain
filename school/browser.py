from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.management import call_command
from playwright.sync_api import sync_playwright
from mountain.settings import local_key


class Browser(StaticLiveServerTestCase):
    # The deterministic fixture uses documented student, class and exam IDs.
    reset_sequences = True

    def test_portal(self):
        call_command("seed")
        call_command("pilot_demo")
        import os

        def capture(name):
            if os.environ.get("MM_CAPTURE"):
                from pathlib import Path

                target = Path(os.environ["MM_CAPTURE"]) / (name + ".png")
                page.screenshot(path=target)
                target.chmod(0o600)

        from .models import Page

        public_ids = list(
            Page.objects.filter(published=True).values_list("pk", flat=True)
        )
        self.assertEqual(len(public_ids), 17)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors = []
            page.on(
                "response",
                lambda response: (
                    errors.append(response.url) if response.status >= 400 else None
                ),
            )
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.set_default_timeout(4000)
            page.goto(self.live_server_url)

            def fits():
                self.assertTrue(
                    page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
                    page.url,
                )

            fits()

            def visit(path):
                response = page.goto(self.live_server_url + path)
                self.assertEqual(response.status, 200, path)
                fits()

            for width in [390, 768, 1280]:
                page.set_viewport_size({"width": width, "height": 850})
                visit("/")
                capture(f"home-{width}")
                for i in public_ids:
                    visit(f"/page/{i}/")
                    capture(f"page-{i}-{width}")
                    self.assertEqual(page.locator("h1").count(), 1)
                    self.assertTrue(page.locator("main").inner_text().strip())
            page.set_viewport_size({"width": 390, "height": 844})
            visit("/page/14/")
            page.get_by_text("नेपाली").click()
            page.get_by_text("सम्पर्क", exact=True).first.wait_for()
            capture("contact-ne")
            page.get_by_text("English", exact=True).click()
            page.get_by_text("Portal login").click()
            for role in [
                "parent",
                "teacher",
                "principal",
                "founder",
                "student",
                "accountant",
                "admin",
            ]:
                page.goto(self.live_server_url + "/login/")
                page.fill("#id_username", role)
                page.fill("#id_password", local_key("demo-" + role))
                page.get_by_text("Sign in").click()
                page.wait_for_url("**/desk/")
                fits()
                for width in [1280, 768, 390]:
                    page.set_viewport_size({"width": width, "height": 850})
                    fits()
                    capture(f"{role}-{width}")
                page.locator("#toggle-nav").click()
                self.assertTrue(page.locator("#menu").is_visible())
                page.locator("#toggle-nav").click()
                self.assertFalse(page.locator("#menu").is_visible())
                page.locator(".lang").click()
                page.wait_for_selector('html[lang="ne"]')
                fits()
                capture(f"{role}-ne")
                page.locator(".lang").click()
                page.wait_for_selector('html[lang="en"]')
                if role == "parent":
                    page.get_by_text("MM-1 ", exact=False).first.click()
                    page.get_by_text("Report card").wait_for()
                    capture("profile")
                    fits()
                    page.evaluate(
                        "window.print = () => { window.printRequested = true }"
                    )
                    page.locator("#report button").click()
                    self.assertTrue(page.evaluate("window.printRequested"))
                    page.emulate_media(media="print")
                    self.assertFalse(page.locator("#fees").is_visible())
                    self.assertTrue(page.locator("#report").is_visible())
                    self.assertTrue(page.pdf().startswith(b"%PDF"))
                    page.emulate_media(media="screen")
                    page.locator("#fees a").first.click()
                    page.wait_for_url("**/receipt/*/")
                    self.assertTrue(page.pdf().startswith(b"%PDF"))
                    capture("receipt")
                    self.assertIn("Payment receipt", page.locator("h1").inner_text())
                    visit("/desk/1/")
                    page.locator("#fees a").last.click()
                    page.wait_for_url("**/receipt/*/")
                    self.assertIn("Invoice", page.locator("h1").inner_text())
                    self.assertTrue(page.pdf().startswith(b"%PDF"))
                if role == "accountant":
                    page.locator("#directory input[name=q]").fill("MM-२१")
                    page.locator("#directory button").first.click()
                    page.wait_for_selector("#directory tbody a[href='/desk/21/']")
                    self.assertEqual(page.locator("#directory tbody tr").count(), 1)
                    capture("found-student")
                    visit("/books/")
                    visit("/finance/")
                    capture("finance")
                    visit("/desk/1/")
                    page.locator("#Record summary").click()
                    fits()
                if role == "admin":
                    for path in [
                        "/registry/",
                        "/accounts/",
                        "/library/",
                        "/inventory/",
                        "/transport/",
                        "/personnel/",
                        "/manage/school/page/",
                    ]:
                        visit(path)
                    visit("/manage/school/fee/")
                if role == "teacher":
                    visit("/roll/")
                    capture("roll")
                    visit("/exams/2/")
                if role == "principal":
                    visit("/exams/2/report/")
                    self.assertTrue(page.pdf().startswith(b"%PDF"))
                    visit("/exams/2/admit/")
                    self.assertTrue(page.pdf().startswith(b"%PDF"))
                if role == "founder":
                    page.set_viewport_size({"width": 1280, "height": 850})
                    fits()
                    page.set_viewport_size({"width": 390, "height": 844})
                visit("/desk/")
                page.get_by_text("Sign out").click()
            browser.close()
            self.assertEqual(errors, [])
