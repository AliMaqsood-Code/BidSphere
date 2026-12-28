from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import SellerProfile, User
from catalog.models import Category, Product

from auctions import services
from auctions.models import Auction


class AuctionFlowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="admin@test.com",
            password="pass12345", is_staff=True,
        )
        self.user = User.objects.create_user(
            username="seller", email="seller@test.com", password="pass12345"
        )
        self.seller = SellerProfile.objects.create(user=self.user, store_name="Shop", verification_status="approved")
        self.category = Category.objects.create(name="Electronics")
        self.product = self.make_product("Camera")

    def make_product(self, name, product_type="physical"):
        return Product.objects.create(
            seller=self.seller, category=self.category, name=name,
            description="Test item", product_type=product_type,
        )

    def make_auction(self, product=None, start_in=-1, end_in=24):
        now = timezone.now()
        return Auction.objects.create(
            product=product or self.product, seller=self.seller,
            title="Test auction", starting_price=1000, minimum_increment=100,
            start_at=now + timedelta(hours=start_in),
            end_at=now + timedelta(hours=end_in),
        )

    def submit(self, auction):
        return services.submit_for_approval(auction, self.user)

    def test_new_auction_is_draft_at_starting_price(self):
        auction = self.make_auction()
        self.assertEqual(auction.status, "draft")
        self.assertEqual(auction.current_price, 1000)

    def test_approve_makes_started_auction_active(self):
        auction = self.submit(self.make_auction())
        auction = services.approve(auction, self.admin)
        self.assertEqual(auction.status, "active")
        self.assertEqual(auction.approved_by, self.admin)
        self.assertEqual(auction.status_history.count(), 2)

    def test_approve_makes_future_auction_scheduled(self):
        auction = self.submit(self.make_auction(start_in=2))
        auction = services.approve(auction, self.admin)
        self.assertEqual(auction.status, "scheduled")

    def test_reject_records_reason(self):
        auction = self.submit(self.make_auction())
        auction = services.reject(auction, self.admin, "Poor description")
        self.assertEqual(auction.status, "rejected")
        self.assertTrue(
            auction.status_history.filter(reason="Poor description").exists()
        )

    def test_normal_user_cannot_approve(self):
        auction = self.submit(self.make_auction())
        with self.assertRaises(PermissionDenied):
            services.approve(auction, self.user)

    def test_draft_cannot_be_approved(self):
        with self.assertRaises(ValidationError):
            services.approve(self.make_auction(), self.admin)

    def test_digital_product_needs_a_file(self):
        ebook = self.make_product("Ebook", "digital")
        with self.assertRaises(ValidationError):
            self.submit(self.make_auction(product=ebook))

    def test_only_one_active_auction_per_product(self):
        first = self.submit(self.make_auction())
        second = self.submit(self.make_auction())
        services.approve(first, self.admin)
        with self.assertRaises(ValidationError):
            services.approve(second, self.admin)