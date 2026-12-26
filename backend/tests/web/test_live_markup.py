from communications import services as comms
from communications.models import Conversation
from config.factories import MarketplaceTestCase


class LiveMarkupTests(MarketplaceTestCase):
    def html(self, url):
        return self.client.get(url).content.decode()

    def test_every_page_loads_the_live_script(self):
        self.assertIn("js/live.js", self.html("/"))

    def test_cards_carry_the_hooks_the_script_updates(self):
        auction = self.make_auction("Brass Lamp")
        html = self.html("/auctions/")
        self.assertIn(f'data-id="{auction.pk}"', html)
        self.assertIn("js-price", html)
        self.assertIn("js-bids", html)
        self.assertIn('data-demo="1"', self.client.get("/styleguide/").content.decode())

    def test_chat_thread_knows_its_last_message(self):
        conversation = Conversation.objects.create(subject="About lamp")
        conversation.participants.add(self.buyer, self.owner)
        message = comms.send_message(conversation, self.owner, "Hello")
        self.client.force_login(self.buyer)
        html = self.html(f"/buyer/messages/{conversation.pk}/")
        self.assertIn('id="thread"', html)
        self.assertIn(f'data-last="{message.pk}"', html)

    def test_order_pages_are_watched_for_changes(self):
        order = self.make_order()
        marker = f'data-live-order="{order.pk}"'
        self.client.force_login(self.buyer)
        self.assertIn(marker, self.html(f"/buyer/orders/{order.pk}/"))
        self.client.force_login(self.owner)
        self.assertIn(marker, self.html(f"/seller/orders/{order.pk}/"))

    def test_the_bell_is_always_present_so_its_badge_can_appear(self):
        self.client.force_login(self.buyer)
        self.assertIn('aria-label="Notifications"', self.html("/"))