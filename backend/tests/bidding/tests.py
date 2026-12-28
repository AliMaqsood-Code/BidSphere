from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import SellerProfile, User
from auctions.models import Auction
from catalog.models import Category, Product

from bidding import services
from bidding.models import BidderRestriction


class BiddingTests(TestCase):
    def setUp(self):
        self.owner = self.make_user("owner")
        self.a = self.make_user("alice")
        self.b = self.make_user("bob")
        seller = SellerProfile.objects.create(user=self.owner, store_name="Shop")
        category = Category.objects.create(name="Electronics")
        product = Product.objects.create(
            seller=seller, category=category, name="Camera",
            description="Test item", product_type="physical",
        )
        now = timezone.now()
        self.auction = Auction.objects.create(
            product=product, seller=seller, title="Camera auction",
            starting_price=1000, minimum_increment=100, status="active",
            start_at=now - timedelta(hours=1), end_at=now + timedelta(hours=24),
        )

    def make_user(self, name):
        return User.objects.create_user(
            username=name, email=f"{name}@test.com", password="pass12345"
        )

    def assert_leader(self, user, amount):
        self.auction.refresh_from_db()
        self.assertEqual(services.top_bid(self.auction).bidder, user)
        self.assertEqual(self.auction.current_price, amount)

    def test_first_bid_at_starting_price(self):
        services.place_bid(self.auction, self.a, 1000)
        self.assert_leader(self.a, 1000)

    def test_bid_below_increment_is_rejected(self):
        services.place_bid(self.auction, self.a, 1000)
        with self.assertRaises(ValidationError):
            services.place_bid(self.auction, self.b, 1050)

    def test_seller_cannot_bid(self):
        with self.assertRaises(PermissionDenied):
            services.place_bid(self.auction, self.owner, 1000)

    def test_restricted_user_cannot_bid(self):
        BidderRestriction.objects.create(user=self.a, reason="Abuse")
        with self.assertRaises(PermissionDenied):
            services.place_bid(self.auction, self.a, 1000)

    def test_cannot_bid_after_end(self):
        self.auction.end_at = timezone.now() - timedelta(minutes=1)
        self.auction.save()
        with self.assertRaises(ValidationError):
            services.place_bid(self.auction, self.a, 1000)

    def test_bid_cannot_be_changed(self):
        bid = services.place_bid(self.auction, self.a, 1000)
        bid.amount = 5000
        with self.assertRaises(ValidationError):
            bid.save()

    def test_auto_bid_responds_to_manual_bid(self):
        services.set_auto_bid(self.auction, self.a, 5000)
        services.place_bid(self.auction, self.b, 2000)
        self.assert_leader(self.a, 2100)

    def test_lower_auto_bid_loses(self):
        services.set_auto_bid(self.auction, self.a, 5000)
        services.set_auto_bid(self.auction, self.b, 3000)
        self.assert_leader(self.a, 3100)

    def test_higher_auto_bid_wins(self):
        services.set_auto_bid(self.auction, self.a, 3000)
        services.set_auto_bid(self.auction, self.b, 5000)
        self.assert_leader(self.b, 3100)

    def test_tie_goes_to_earlier_auto_bid(self):
        services.set_auto_bid(self.auction, self.a, 5000)
        services.set_auto_bid(self.auction, self.b, 5000)
        self.assert_leader(self.a, 5000)

    def test_late_bid_extends_auction_only_up_to_limit(self):
        self.auction.end_at = timezone.now() + timedelta(seconds=60)
        self.auction.extension_enabled = True
        self.auction.extension_window_seconds = 600
        self.auction.extension_seconds = 120
        self.auction.max_extensions = 1
        self.auction.save()
        services.place_bid(self.auction, self.a, 1000)
        services.place_bid(self.auction, self.b, 1100)
        self.assertEqual(self.auction.extensions.count(), 1)