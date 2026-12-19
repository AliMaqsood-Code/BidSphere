import shutil
import tempfile
from unittest.mock import patch

from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile

from config.factories import MarketplaceTestCase

from accounts.models import SellerVerificationDocument


class DashboardTests(MarketplaceTestCase):
    def get(self, user, name):
        self.client.force_login(user)
        return self.client.get(f"/api/dashboard/{name}/")

    def test_buyer_watchlist(self):
        auction = self.make_auction()
        self.buyer.watchlist.create(auction=auction)
        data = self.get(self.buyer, "buyer").json()
        self.assertEqual(len(data["watchlist"]), 1)

    def test_seller_sales(self):
        order = self.make_order()
        order.status = "completed"
        order.save()
        data = self.get(self.owner, "seller").json()
        self.assertEqual(float(data["sales"]), 1200)

    def test_admin_stats_are_protected(self):
        self.assertEqual(self.get(self.buyer, "admin").status_code, 403)
        self.assertEqual(self.get(self.admin, "admin").status_code, 200)

    def test_document_upload(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        field = SellerVerificationDocument._meta.get_field("document_file")
        self.client.force_login(self.owner)
        url = "/api/accounts/seller/documents/"
        with patch.object(field, "storage", FileSystemStorage(location=folder)):
            for name, status in (("id.exe", 400), ("id.pdf", 200)):
                file = SimpleUploadedFile(name, b"data")
                response = self.client.post(
                    url, {"document_type": "cnic", "file": file}
                )
                self.assertEqual(response.status_code, status)