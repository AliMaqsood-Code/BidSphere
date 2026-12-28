from datetime import timedelta

from django.utils import timezone

from auctions.models import Auction
from communications import services as comms
from communications.models import Conversation, NotificationPreference, Review, ReviewResponse
from communications.services import notify
from config.factories import MarketplaceTestCase
from orders.models import Order
from search.models import SavedSearch, SearchAlert

PAGES = ["/buyer/messages/", "/buyer/notifications/", "/buyer/searches/",
         "/buyer/reviews/", "/buyer/settings/"]


class MoreCase(MarketplaceTestCase):
    def html(self, url):
        return self.client.get(url).content.decode()

    def chat(self):
        auction = self.make_auction("Brass Lamp")
        conversation = Conversation.objects.create(subject="About lamp", auction=auction)
        conversation.participants.add(self.buyer, self.owner)
        comms.send_message(conversation, self.owner, "Hello buyer")
        return conversation


class AccessTests(MoreCase):
    def test_pages_need_login(self):
        for url in PAGES:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)

    def test_pages_render_and_nothing_is_marked_soon(self):
        self.client.force_login(self.buyer)
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertNotIn("Soon", self.html("/buyer/"))


class MessageTests(MoreCase):
    def test_list_thread_and_read_marking(self):
        conversation = self.chat()
        self.client.force_login(self.buyer)
        listing = self.html("/buyer/messages/")
        self.assertIn("Shop", listing)
        self.assertIn("badge-count", listing)
        thread = self.html(f"/buyer/messages/{conversation.pk}/")
        self.assertIn("Hello buyer", thread)
        self.assertFalse(conversation.messages.filter(is_read=False).exists())
        response = self.client.get("/buyer/messages/")
        self.assertEqual(response.context["rows"][0]["unread"], 0)
        badges = {item["key"]: item["badge"] for item in response.context["nav"]}
        self.assertEqual(badges["messages"], 0)
        self.assertEqual(badges["notifications"], 1)

    def test_strangers_cannot_open_a_thread(self):
        conversation = self.chat()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/buyer/messages/{conversation.pk}/").status_code, 404)

    def test_order_page_offers_a_message_box(self):
        order = self.make_order()
        self.client.force_login(self.buyer)
        self.assertIn("/api/conversations/", self.html(f"/buyer/orders/{order.pk}/"))

    def test_sidebar_badge_counts_unread_messages(self):
        self.chat()
        self.client.force_login(self.buyer)
        self.assertIn("badge-count", self.html("/buyer/"))


class NotificationTests(MoreCase):
    def test_links_and_privacy(self):
        order = self.make_order()
        auction = self.make_auction("Lamp")
        notify(self.buyer, "order", "Order news", "Body one", order=order)
        notify(self.buyer, "auction", "Auction news", "Body two", auction=auction)
        notify(self.other, "auction", "Secret news", "Hidden body")
        self.client.force_login(self.buyer)
        html = self.html("/buyer/notifications/")
        self.assertIn(f"/buyer/orders/{order.pk}/", html)
        self.assertIn(f"/auctions/{auction.pk}/", html)
        self.assertNotIn("Secret news", html)


class SearchPageTests(MoreCase):
    def test_saved_searches_are_listed_with_a_run_link(self):
        SavedSearch.objects.create(
            user=self.buyer, name="Cheap cameras", query_text="camera",
            category=self.category, maximum_price=5000,
        )
        SavedSearch.objects.create(user=self.other, name="Not mine")
        self.client.force_login(self.buyer)
        html = self.html("/buyer/searches/")
        self.assertIn("Cheap cameras", html)
        self.assertIn("q=camera", html)
        self.assertIn("max=5000", html)
        self.assertNotIn("Not mine", html)

    def test_alerts_show_as_new_once(self):
        search = SavedSearch.objects.create(user=self.buyer, name="Lamps", is_alert_enabled=True)
        auction = self.make_auction("Brass Lamp")
        SearchAlert.objects.create(saved_search=search, auction=auction, product=auction.product)
        self.client.force_login(self.buyer)
        self.assertIn("is-new", self.html("/buyer/searches/"))
        self.assertNotIn("is-new", self.html("/buyer/searches/"))


class ReviewAndSettingsTests(MoreCase):
    def test_reviews_page(self):
        order = self.make_order()
        Order.objects.filter(pk=order.pk).update(status="completed")
        self.client.force_login(self.buyer)
        self.assertIn(order.order_number, self.html("/buyer/reviews/"))
        review = Review.objects.create(
            order=order, reviewer=self.buyer, seller=self.seller, rating=4, comment="Nice"
        )
        ReviewResponse.objects.create(review=review, seller=self.seller, response_text="Thanks!")
        html = self.html("/buyer/reviews/")
        self.assertNotIn(order.order_number, html)
        self.assertIn("Nice", html)
        self.assertIn("Thanks!", html)

    def test_settings_reflect_saved_preferences(self):
        NotificationPreference.objects.create(user=self.buyer, bid_updates=False)
        self.client.force_login(self.buyer)
        html = self.html("/buyer/settings/")
        self.assertIn(self.buyer.email, html)
        self.assertIn('name="auction_updates" checked', html)
        self.assertNotIn('name="bid_updates" checked', html)
        self.assertNotIn("promotion_updates", html)