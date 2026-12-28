import importlib

from django.test import SimpleTestCase, override_settings
from django.urls import clear_url_caches, resolve


class MediaRouteTests(SimpleTestCase):
    def reload_urls(self):
        import config.urls
        importlib.reload(config.urls)
        clear_url_caches()

    def test_uploaded_files_are_served_while_developing(self):
        self.addCleanup(self.reload_urls)
        with override_settings(DEBUG=True):
            self.reload_urls()
            self.assertEqual(resolve("/media/products/iphone-1.jpg").kwargs["path"], "products/iphone-1.jpg")