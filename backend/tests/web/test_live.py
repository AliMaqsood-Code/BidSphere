from communications import services as comms
from communications.models import Conversation
from communications.services import notify
from bidding.services import place_bid
from config.factories import MarketplaceTestCase


class LiveCase(MarketplaceTestCase):
    def live(self, **params):
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return self.client.get(f"/api/live/?{query}").json()

    def chat(self):
        conversation = Conversation.objects.create(subject="About lamp")
        conversation.participants.add(self.buyer, self.owner)
        return conversation


class PublicNumbersTests(LiveCase):
    def test_anonymous_visitors_only_get_public_auctions(self):
        live = self.make_auction("Live Lamp")
        draft = self.make_auction("Draft Lamp", status="draft")
        data = self.live(auctions=f"{live.pk},{draft.pk},abc,-3,999999")
        self.assertEqual(set(data["auctions"]), {str(live.pk)})
        self.assertNotIn("unread_notifications", data)
        self.assertNotIn("new", data)

    def test_numbers_follow_the_bids(self):
        auction = self.make_auction()
        place_bid(auction, self.buyer, 1000)
        numbers = self.live(auctions=auction.pk)["auctions"][str(auction.pk)]
        self.assertEqual(numbers["price"], "1000.00")
        self.assertEqual(numbers["bids"], 1)
        self.assertEqual(numbers["status"], "active")


class NotificationTests(LiveCase):
    def test_baseline_then_only_new_notifications(self):
        self.client.force_login(self.buyer)
        baseline = self.live()["latest_id"]
        notify(self.buyer, "bid", "You were outbid", "On Lamp")
        second = self.live(since=baseline)
        self.assertEqual([n["title"] for n in second["new"]], ["You were outbid"])
        self.assertEqual(self.live(since=second["latest_id"])["new"], [])
        self.assertGreaterEqual(second["unread_notifications"], 1)

    def test_links_point_to_the_right_dashboard(self):
        order = self.make_order()
        notify(self.buyer, "order", "Order updated", "x", order=order)
        notify(self.owner, "order", "Order updated", "x", order=order)
        self.client.force_login(self.buyer)
        self.assertEqual(self.live(since=0)["new"][-1]["link"], f"/buyer/orders/{order.pk}/")
        self.client.force_login(self.owner)
        self.assertEqual(self.live(since=0)["new"][-1]["link"], f"/seller/orders/{order.pk}/")

    def test_staff_counts_are_only_for_staff(self):
        self.client.force_login(self.admin)
        self.assertEqual(set(self.live()["staff"]), {"auctions", "sellers", "reports", "disputes"})
        self.client.force_login(self.buyer)
        self.assertNotIn("staff", self.live())


class MessageTests(LiveCase):
    def test_unread_count_and_thread_updates(self):
        conversation = self.chat()
        first = comms.send_message(conversation, self.owner, "one")
        self.client.force_login(self.buyer)
        self.assertEqual(self.live()["unread_messages"], 1)
        data = self.live(thread=conversation.pk, after=0)
        self.assertEqual([m["text"] for m in data["messages"]], ["one"])
        self.assertFalse(data["messages"][0]["mine"])
        self.assertEqual(data["messages"][0]["who"], "Shop")
        self.assertEqual(self.live()["unread_messages"], 0)
        comms.send_message(conversation, self.buyer, "two")
        later = self.live(thread=conversation.pk, after=first.pk)["messages"]
        self.assertEqual([(m["text"], m["mine"], m["who"]) for m in later], [("two", True, "You")])

    def test_strangers_get_no_messages(self):
        conversation = self.chat()
        comms.send_message(conversation, self.owner, "private")
        self.client.force_login(self.other)
        self.assertNotIn("messages", self.live(thread=conversation.pk, after=0))


class OrderStatusTests(LiveCase):
    def test_only_the_two_parties_can_watch_an_order(self):
        order = self.make_order()
        for user in (self.buyer, self.owner):
            self.client.force_login(user)
            self.assertEqual(self.live(order=order.pk)["order"]["status"], "pending_payment")
        self.client.force_login(self.other)
        self.assertNotIn("order", self.live(order=order.pk))