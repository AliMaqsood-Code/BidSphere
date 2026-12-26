from django.contrib.staticfiles import finders
from django.test import TestCase


class FaviconTests(TestCase):
    def test_icon_exists_and_is_linked(self):
        self.assertIsNotNone(finders.find("images/favicon.svg"))
        self.assertIn("favicon.svg", self.client.get("/").content.decode())