from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from accounts.models import Address, SellerProfile, User
from auctions.models import Auction
from bidding.services import place_bid
from catalog.models import Category, Product

from orders.models import Order
from orders.services import close_auction


class AuctionClosingTests(TestCase):
    def setUp(self):
        owner = self.make_user("owner")
        self.buyer = self.make_user("buyer")
        seller = SellerProfile.objects.create(user=owner, store_name="Shop")
        category = Category.objects.create(name="Electronics")
        product = Product.objects.create(
            seller=seller, category=category, name="Camera",
            description="Test item", product_type="physical",
        )
        now = timezone.now()
        self.auction = Auction.objects.create(
            product=product, seller=seller, title="Camera auction",
            starting_price=1000, minimum_increment=100, delivery_fee=200,
            status="active",
            start_at=now - timedelta(hours=1), end_at=now + timedelta(hours=1),
        )

    def make_user(self, name):
        return User.objects.create_user(
            username=name, email=f"{name}@test.com", password="pass12345"
        )

    def expire(self):
        Auction.objects.filter(pk=self.auction.pk).update(
            end_at=timezone.now() - timedelta(minutes=1)
        )

    def close(self):
        self.expire()
        return close_auction(self.auction.pk)

    def test_winner_gets_order_and_invoice(self):
        place_bid(self.auction, self.buyer, 1000)
        self.assertEqual(self.close().status, "sold")
        order = Order.objects.get()
        self.assertEqual(order.buyer, self.buyer)
        self.assertEqual(order.total_amount, 1200)
        self.assertEqual(order.invoice.total_amount, 1200)
        self.assertEqual(order.items.count(), 1)

    def test_no_bids_means_unsold(self):
        self.assertEqual(self.close().status, "unsold")
        self.assertEqual(Order.objects.count(), 0)

    def test_unmet_reserve_means_unsold(self):
        Auction.objects.filter(pk=self.auction.pk).update(reserve_price=5000)
        place_bid(self.auction, self.buyer, 1000)
        self.assertEqual(self.close().status, "unsold")
        self.assertEqual(Order.objects.count(), 0)

    def test_closing_twice_creates_one_order(self):
        place_bid(self.auction, self.buyer, 1000)
        self.close()
        self.assertIsNone(close_auction(self.auction.pk))
        self.assertEqual(Order.objects.count(), 1)

    def test_running_auction_is_not_closed(self):
        self.assertIsNone(close_auction(self.auction.pk))

    def test_address_snapshot_does_not_change(self):
        address = Address.objects.create(
            user=self.buyer, label="Home", recipient_name="Buyer",
            phone_number="0300", address_line_1="Street 1", city="Lahore",
            country="Pakistan", is_default=True,
        )
        place_bid(self.auction, self.buyer, 1000)
        self.close()
        address.city = "Karachi"
        address.save()
        self.assertEqual(Order.objects.get().address.city, "Lahore")

    def test_command_closes_expired_auction(self):
        self.expire()
        call_command("process_expired_auctions", stdout=StringIO())
        self.auction.refresh_from_db()
        self.assertEqual(self.auction.status, "unsold")

    def test_command_activates_scheduled_auction(self):
        Auction.objects.filter(pk=self.auction.pk).update(status="scheduled")
        call_command("process_expired_auctions", stdout=StringIO())
        self.auction.refresh_from_db()
        self.assertEqual(self.auction.status, "active")