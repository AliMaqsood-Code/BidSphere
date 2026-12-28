from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.models import SellerProfile, User
from auctions.models import Auction
from bidding.services import place_bid
from catalog.models import Category, Product
from orders.services import close_auction

from communications import services
from communications.models import Conversation, NotificationPreference


class CommunicationTests(TestCase):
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
            start_at=now - timedelta(hours=1), end_at=now + timedelta(hours=1),
        )

    def make_user(self, name):
        return User.objects.create_user(
            username=name, email=f"{name}@test.com", password="pass12345"
        )

    def has(self, user, title):
        return user.notifications.filter(title=title).exists()

    def sold_order(self):
        place_bid(self.auction, self.a, 1000)
        Auction.objects.filter(pk=self.auction.pk).update(
            end_at=timezone.now() - timedelta(minutes=1)
        )
        return close_auction(self.auction.pk).order

    def completed_order(self):
        order = self.sold_order()
        order.status = "completed"
        order.save()
        return order

    def chat(self):
        conversation = Conversation.objects.create(subject="Question")
        conversation.participants.add(self.a, self.owner)
        return conversation

    def test_outbid_user_is_notified(self):
        place_bid(self.auction, self.a, 1000)
        place_bid(self.auction, self.b, 1100)
        self.assertTrue(self.has(self.a, "You were outbid"))

    def test_seller_hears_about_new_bid(self):
        place_bid(self.auction, self.a, 1000)
        self.assertTrue(self.has(self.owner, "New bid"))

    def test_preference_turns_off_bid_updates(self):
        NotificationPreference.objects.create(user=self.a, bid_updates=False)
        place_bid(self.auction, self.a, 1000)
        place_bid(self.auction, self.b, 1100)
        self.assertFalse(self.has(self.a, "You were outbid"))

    def test_winner_is_notified(self):
        self.sold_order()
        self.assertTrue(self.has(self.a, "You won"))

    def test_order_status_change_notifies(self):
        self.completed_order()
        self.assertTrue(self.has(self.a, "Order updated"))

    def test_message_notifies_other_participant(self):
        services.send_message(self.chat(), self.a, "Is it new?")
        self.assertTrue(self.has(self.owner, "New message"))
        self.assertFalse(self.has(self.a, "New message"))

    def test_outsider_cannot_send_or_read(self):
        conversation = self.chat()
        with self.assertRaises(PermissionDenied):
            services.send_message(conversation, self.b, "Hello")
        with self.assertRaises(PermissionDenied):
            services.read_messages(conversation, self.b)

    def test_review_needs_completed_order(self):
        with self.assertRaises(ValidationError):
            services.create_review(self.sold_order(), self.a, 5)

    def test_rating_must_be_valid(self):
        with self.assertRaises(ValidationError):
            services.create_review(self.completed_order(), self.a, 6)

    def test_only_seller_can_respond(self):
        review = services.create_review(self.completed_order(), self.a, 5)
        with self.assertRaises(PermissionDenied):
            services.respond_to_review(review, self.b, "Thanks")
        services.respond_to_review(review, self.owner, "Thanks")