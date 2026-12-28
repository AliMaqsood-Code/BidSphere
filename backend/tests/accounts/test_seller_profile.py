import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from accounts.models import SellerProfile
from config.factories import MarketplaceTestCase
from tests.catalog.tests import GIF


class SellerProfileApiTests(MarketplaceTestCase):
    def patch(self, data):
        return self.client.patch(
            "/api/accounts/seller/", data, content_type="application/json"
        )

    def test_seller_updates_the_store(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.patch({"store_name": "Renamed"}).status_code, 200)
        self.seller.refresh_from_db()
        self.assertEqual(self.seller.store_name, "Renamed")

    def test_store_names_stay_unique(self):
        SellerProfile.objects.create(user=self.other, store_name="Taken")
        self.client.force_login(self.owner)
        self.assertEqual(self.patch({"store_name": "Taken"}).status_code, 400)

    def test_non_sellers_cannot_edit(self):
        self.client.force_login(self.buyer)
        self.assertEqual(self.patch({"store_name": "X"}).status_code, 404)

    def test_logo_upload_checks_the_file(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        self.client.force_login(self.owner)
        with override_settings(MEDIA_ROOT=folder):
            bad = SimpleUploadedFile("logo.gif", b"not an image")
            self.assertEqual(self.client.post("/api/accounts/seller/logo/", {"logo": bad}).status_code, 400)
            good = SimpleUploadedFile("logo.gif", GIF)
            self.assertEqual(self.client.post("/api/accounts/seller/logo/", {"logo": good}).status_code, 200)
        self.seller.refresh_from_db()
        self.assertTrue(self.seller.store_logo)