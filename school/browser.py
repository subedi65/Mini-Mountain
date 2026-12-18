from django.test import LiveServerTestCase
from django.core.management import call_command
from playwright.sync_api import sync_playwright
from mountain.settings import local_key


class Browser(LiveServerTestCase):
    def test_portal(self):
        call_command("seed")
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(4000)
            page.goto(self.live_server_url)

            def fits():
                self.assertTrue(
                    page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                )

            fits()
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
                page.fill("#id_password", local_key("MM_PASSWORD"))
                page.get_by_text("Sign in").click()
                page.wait_for_url("**/desk/")
                fits()
                if role == "parent":
                    page.get_by_text("MM-1 ", exact=False).first.click()
                    page.get_by_text("Report card").wait_for()
                    fits()
                page.get_by_text("Sign out").click()
            browser.close()
