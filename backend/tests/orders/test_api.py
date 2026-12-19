import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from accounts.models import Address
from auctions.models import Auction
from catalog.models import DigitalAssetVersion, Product
from config.factories import MarketplaceTestCase
from promotions.models import Coupon

from orders.services import create_order


class OrderApiTests(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        storage = patch.object(
            DigitalAssetVersion._meta.get_field("file"),
            "storage",
            FileSystemStorage(location=folder),
        )
        storage.start()
        self.addCleanup(storage.stop)

    def act(self, user, order, name, data=None):
        self.client.force_login(user)
        return self.client.post(
            f"/api/orders/{order.pk}/{name}/", data or {},
            content_type="application/json",
        )

    def make_digital_product(self):
        return Product.objects.create(
            seller=self.seller, category=self.category, name="Book",
            description="Test item", product_type="digital",
        )

    def upload(self, product, filename):
        self.client.force_login(self.owner)
        return self.client.post(
            f"/api/catalog/products/{product.pk}/assets/",
            {"title": "Book", "file": SimpleUploadedFile(filename, b"data")},
        )

    def buy_digital(self):
        product = self.make_digital_product()
        self.upload(product, "book.pdf")
        now = timezone.now()
        auction = Auction.objects.create(
            product=product, seller=self.seller, title="Book", status="sold",
            starting_price=1000, minimum_increment=100, winner=self.buyer,
            start_at=now - timedelta(days=2), end_at=now - timedelta(days=1),
        )
        order = create_order(auction, 1000)
        self.act(self.buyer, order, "payment-method", {"method": "in_person_cash"})
        self.act(self.owner, order, "cash")

    def test_only_parties_can_see_order(self):
        order = self.make_order()
        url = f"/api/orders/{order.pk}/"
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_cash_on_delivery_flow(self):
        address = Address.objects.create(
            user=self.buyer, label="Home", recipient_name="Buyer",
            phone_number="0300", address_line_1="Street 1", city="Lahore",
            country="Pakistan",
        )
        order = self.make_order()
        self.act(self.buyer, order, "address", {"address_id": address.pk})
        self.act(
            self.buyer, order, "payment-method", {"method": "cash_on_delivery"}
        )
        for name in ("confirm", "ship", "delivered"):
            self.assertEqual(self.act(self.owner, order, name).status_code, 200)
        response = self.act(self.owner, order, "cash")
        self.assertEqual(response.json()["status"], "completed")

    def test_buyer_cannot_record_cash(self):
        order = self.make_order()
        self.assertEqual(self.act(self.buyer, order, "cash").status_code, 403)

    def test_cannot_use_another_users_address(self):
        address = Address.objects.create(
            user=self.other, label="Home", recipient_name="Other",
            phone_number="0300", address_line_1="Street 2", city="Lahore",
            country="Pakistan",
        )
        response = self.act(
            self.buyer, self.make_order(), "address", {"address_id": address.pk}
        )
        self.assertEqual(response.status_code, 404)

    def test_coupon(self):
        now = timezone.now()
        Coupon.objects.create(
            code="FLAT100", discount_type="fixed", discount_value=100,
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1),
        )
        response = self.act(
            self.buyer, self.make_order(), "coupon", {"code": "flat100"}
        )
        self.assertEqual(response.json()["total_amount"], "1100.00")

    def test_seller_sales_list(self):
        self.make_order()
        self.client.force_login(self.owner)
        response = self.client.get("/api/orders/?role=seller")
        self.assertEqual(len(response.json()["results"]), 1)

    def test_buyer_can_download_purchase(self):
        self.buy_digital()
        self.client.force_login(self.buyer)
        results = self.client.get("/api/orders/downloads/").json()["results"]
        response = self.client.get(results[0]["url"])
        self.assertEqual(b"".join(response.streaming_content), b"data")

    def test_other_user_cannot_download(self):
        self.buy_digital()
        access = self.buyer.digital_accesses.get()
        self.client.force_login(self.other)
        response = self.client.get(
            f"/api/orders/downloads/{access.access_token}/"
        )
        self.assertEqual(response.status_code, 403)

    def test_unsafe_file_type_is_rejected(self):
        response = self.upload(self.make_digital_product(), "virus.exe")
        self.assertEqual(response.status_code, 400)