from config.factories import MarketplaceTestCase
from orders.payments import choose_payment_method, mark_delivered, confirm_order, record_cash


class CommunicationApiTests(MarketplaceTestCase):
    def send(self, user, url, data=None):
        self.client.force_login(user)
        return self.client.post(
            f"/api/{url}", data or {}, content_type="application/json"
        )

    def completed_order(self):
        order = self.make_order()
        order.status = "completed"
        order.save()
        return order

    def start_chat(self):
        auction = self.make_auction()
        data = {"auction_id": auction.pk, "message": "Is it new?"}
        return self.send(self.buyer, "conversations/", data).json()["id"]

    def test_seller_reads_message(self):
        pk = self.start_chat()
        self.client.force_login(self.owner)
        response = self.client.get(f"/api/conversations/{pk}/")
        self.assertEqual(response.json()["results"][0]["message"], "Is it new?")

    def test_outsider_cannot_read(self):
        pk = self.start_chat()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/api/conversations/{pk}/").status_code, 404)

    def test_mark_all_read(self):
        self.start_chat()
        self.send(self.owner, "notifications/read-all/")
        self.assertEqual(self.client.get("/api/notifications/").json()["unread"], 0)

    def test_review_and_single_response(self):
        order = self.completed_order()
        data = {"order_id": order.pk, "rating": 5}
        pk = self.send(self.buyer, "reviews/", data).json()["id"]
        url = f"reviews/{pk}/response/"
        self.assertEqual(
            self.send(self.owner, url, {"response": "Thanks"}).status_code, 201
        )
        self.assertEqual(
            self.send(self.owner, url, {"response": "Again"}).status_code, 400
        )

    def test_review_needs_completed_order(self):
        data = {"order_id": self.make_order().pk, "rating": 5}
        self.assertEqual(self.send(self.buyer, "reviews/", data).status_code, 400)

    def test_buyer_hears_about_payment(self):
        order = self.make_order()
        choose_payment_method(order, self.buyer, "cash_collection")
        confirm_order(order, self.owner)
        mark_delivered(order, self.owner)
        record_cash(order, self.owner)
        self.assertTrue(
            self.buyer.notifications.filter(title="Payment confirmed").exists()
        )