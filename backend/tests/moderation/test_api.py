from config.factories import MarketplaceTestCase


class ModerationApiTests(MarketplaceTestCase):
    def send(self, user, url, data=None):
        self.client.force_login(user)
        return self.client.post(
            f"/api/{url}", data or {}, content_type="application/json"
        )

    def open(self):
        data = {
            "order_id": self.make_order().pk,
            "reason": "damaged", "description": "Broken",
        }
        return self.send(self.buyer, "disputes/", data).json()["id"]

    def test_seller_can_reply(self):
        url = f"disputes/{self.open()}/"
        response = self.send(self.owner, url, {"message": "Sorry"})
        self.assertEqual(len(response.json()["messages"]), 1)

    def test_outsider_cannot_see_dispute(self):
        url = f"/api/disputes/{self.open()}/"
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_only_admin_resolves(self):
        url = f"disputes/{self.open()}/resolve/"
        data = {"resolution": "Refunded"}
        self.assertEqual(self.send(self.buyer, url, data).status_code, 403)
        self.assertEqual(self.send(self.admin, url, data).status_code, 200)

    def test_report_seller(self):
        data = {"seller_id": self.seller.pk, "reason": "spam"}
        response = self.send(self.buyer, "reports/users/", data)
        self.assertEqual(response.status_code, 201)

    def test_report_auction(self):
        data = {"auction_id": self.make_auction().pk, "reason": "fake"}
        response = self.send(self.buyer, "reports/auctions/", data)
        self.assertEqual(response.status_code, 201)