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

                root = Path(os.environ["MM_CAPTURE"])
                if root.is_symlink() or not root.name.startswith(".local"):
                    raise RuntimeError("Use an ignored .local capture folder.")
                root.mkdir(mode=0o700, exist_ok=True)
                if root.stat().st_mode & 0o077:
                    raise RuntimeError("Use a private capture directory.")
                target = root / (name + ".png")
                if target.is_symlink():
                    raise RuntimeError("Choose a local screenshot destination.")
                page.screenshot(path=target)
                target.chmod(0o600)

        from .models import Page

        public_ids = list(
            Page.objects.filter(published=True).values_list("pk", flat=True)
        )
        self.assertEqual(len(public_ids), 17)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=os.environ.get("MM_BROWSER", "chrome"))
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
                page.keyboard.press("Escape")
                self.assertTrue(
                    page.locator("#toggle-nav").evaluate(
                        "(el)=>document.activeElement===el"
                    )
                )
                self.assertFalse(page.locator("#menu").is_visible())
                page.locator(".lang").click()
                page.wait_for_selector('html[lang="ne"]')
                fits()
                capture(f"{role}-ne")
                page.locator(".lang").click()
                page.wait_for_selector('html[lang="en"]')
                page.emulate_media(color_scheme="dark")
                capture(f"{role}-dark")
                page.emulate_media(color_scheme="light")
                visit("/search/")
                page.locator("#find").fill("MM-१")
                page.locator("#find").press("Enter")
                page.wait_for_url("**/search/?q=*")
                fits()
                self.assertEqual(
                    page.locator('a.match[href="/desk/1/"]').count(),
                    int(role not in ("founder", "teacher")),
                )
                visit("/desk/")
                if role == "parent":
                    page.locator('.family a[href="/desk/1/"]').first.click()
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
                        "/admissions/",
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
                    visit("/page/3/")
                    page.fill("#id_name", "Sample New Pupil")
                    page.fill("#id_level", "Nursery")
                    page.fill("#id_guardian", "Demo Guardian")
                    page.get_by_text("Submit demo application").click()
                    page.get_by_text("Application received for demo review.").wait_for()
                    visit("/admissions/")
                    page.get_by_text("Sample New Pupil", exact=False).first.click()
                    page.locator("#id_decision").wait_for()
                    capture("admission-review")
                    self.assertTrue(page.pdf().startswith(b"%PDF"))
                    for i in range(3):
                        page.locator('input[name="documents"]').nth(i).check()
                    page.fill("#id_note", "Reviewed synthetic checklist")
                    page.select_option("#id_decision", "Approved")
                    page.on("dialog", lambda dialog: dialog.accept())
                    page.get_by_text("Save review").click()
                    page.wait_for_selector("#id_room")
                    page.select_option("#id_room", "1")
                    page.fill("#id_guardian", "parent")
                    page.fill("#id_roll", "250")
                    page.check("#id_confirm")
                    page.get_by_text("Register and invoice").click()
                    page.locator('a[href="/desk/1001/"]').wait_for()
                    capture("admission-complete")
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
