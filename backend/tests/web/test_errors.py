from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory

from config.factories import MarketplaceTestCase


class ErrorPageTests(MarketplaceTestCase):
    def test_unknown_address_shows_the_branded_404(self):
        response = self.client.get("/definitely/not/here/")
        html = response.content.decode()
        self.assertEqual(response.status_code, 404)
        self.assertIn("Page not found", html)
        self.assertIn("Browse auctions", html)

    def test_403_and_500_pages_render(self):
        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        self.assertIn("don't have access", render_to_string("403.html", request=request))
        self.assertIn("Something went wrong", render_to_string("500.html"))

    def test_pages_are_mobile_ready(self):
        html = self.client.get("/").content.decode()
        self.assertIn('name="viewport"', html)
        self.assertIn("width=device-width", html)