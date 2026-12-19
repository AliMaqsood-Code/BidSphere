from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import Address, SellerProfile, User
from auctions.models import Auction
from catalog.models import Category, DigitalAsset, DigitalAssetVersion, Product

from orders import payments
from orders.services import create_order


class PaymentTests(TestCase):
    def setUp(self):
        self.owner = self.make_user("owner")
        self.buyer = self.make_user("buyer")
        self.seller = SellerProfile.objects.create(user=self.owner, store_name="Shop")
        self.category = Category.objects.create(name="Items")

    def make_user(self, name):
        return User.objects.create_user(
            username=name, email=f"{name}@test.com", password="pass12345"
        )

    def add_address(self):
        return Address.objects.create(
            user=self.buyer, label="Home", recipient_name="Buyer",
            phone_number="0300", address_line_1="Street 1", city="Lahore",
            country="Pakistan", is_default=True,
        )

    def make_order(self, product_type="physical"):
        product = Product.objects.create(
            seller=self.seller, category=self.category, name=product_type,
            description="Test item", product_type=product_type,
        )
        if product_type == "digital":
            asset = DigitalAsset.objects.create(product=product, title="File")
            # bulk_create skips save(), so no real file is needed
            version = DigitalAssetVersion.objects.bulk_create([
                DigitalAssetVersion(
                    asset=asset, version_number=1, file="digital_assets/test.zip"
                )
            ])[0]
            asset.current_version = version
            asset.save()
        now = timezone.now()
        auction = Auction.objects.create(
            product=product, seller=self.seller, title="Auction",
            starting_price=1000, minimum_increment=100, status="sold",
            delivery_fee=0 if product_type == "digital" else 200,
            winner=self.buyer,
            start_at=now - timedelta(days=2), end_at=now - timedelta(days=1),
        )
        return create_order(auction, 1000)

    def choose(self, order, method):
        return payments.choose_payment_method(order, self.buyer, method)

    def test_cash_on_delivery_flow(self):
        self.add_address()
        order = self.make_order()
        self.choose(order, "cash_on_delivery")
        payments.confirm_order(order, self.owner)
        payments.ship_order(order, self.owner, "TCS", "123")
        payments.mark_delivered(order, self.owner)
        order = payments.record_cash(order, self.owner)
        self.assertEqual(order.status, "completed")
        payment = order.payments.get()
        self.assertEqual(payment.status, "confirmed")
        self.assertEqual(payment.amount, 1200)
        self.assertEqual(payment.history.count(), 1)

    def test_collection_has_no_delivery_fee(self):
        order = self.make_order()
        payment = self.choose(order, "cash_collection")
        order.refresh_from_db()
        self.assertEqual(payment.amount, 1000)
        self.assertEqual(order.invoice.total_amount, 1000)

    def test_cash_cannot_be_recorded_before_delivery(self):
        order = self.make_order()
        self.choose(order, "cash_collection")
        with self.assertRaises(ValidationError):
            payments.record_cash(order, self.owner)

    def test_buyer_cannot_record_cash(self):
        order = self.make_order()
        self.choose(order, "cash_collection")
        with self.assertRaises(PermissionDenied):
            payments.record_cash(order, self.buyer)

    def test_delivery_needs_an_address(self):
        order = self.make_order()
        self.choose(order, "cash_on_delivery")
        with self.assertRaises(ValidationError):
            payments.confirm_order(order, self.owner)

    def test_physical_order_rejects_digital_method(self):
        with self.assertRaises(ValidationError):
            self.choose(self.make_order(), "in_person_cash")

    def test_digital_access_only_after_cash(self):
        order = self.make_order("digital")
        self.choose(order, "in_person_cash")
        self.assertEqual(self.buyer.digital_accesses.count(), 0)
        order = payments.record_cash(order, self.owner)
        self.assertEqual(order.status, "completed")
        self.assertEqual(self.buyer.digital_accesses.count(), 1)

    def test_other_user_cannot_download(self):
        order = self.make_order("digital")
        self.choose(order, "in_person_cash")
        payments.record_cash(order, self.owner)
        access = self.buyer.digital_accesses.get()
        with self.assertRaises(PermissionDenied):
            payments.download_file(access.access_token, self.owner)

    def test_download_is_counted(self):
        order = self.make_order("digital")
        self.choose(order, "in_person_cash")
        payments.record_cash(order, self.owner)
        access = self.buyer.digital_accesses.get()
        payments.download_file(access.access_token, self.buyer)
        access.refresh_from_db()
        self.assertEqual(access.download_count, 1)