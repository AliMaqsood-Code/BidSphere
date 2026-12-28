from config.factories import MarketplaceTestCase


class ReturnTests(MarketplaceTestCase):
    def send(self, user, url, data=None):
        self.client.force_login(user)
        return self.client.post(
            f"/api/orders/{url}", data or {}, content_type="application/json"
        )

    def request(self, status="completed"):
        order = self.make_order()
        order.status = status
        order.save()
        data = {"reason": "damaged", "description": "Broken"}
        return self.send(self.buyer, f"{order.pk}/return/", data)

    def test_return_flow(self):
        pk = self.request().json()["id"]
        self.send(self.owner, f"returns/{pk}/approve/")
        response = self.send(self.owner, f"returns/{pk}/complete/")
        self.assertEqual(response.json()["status"], "completed")

    def test_order_must_be_completed(self):
        self.assertEqual(self.request("pending_payment").status_code, 400)

    def test_buyer_cannot_approve(self):
        pk = self.request().json()["id"]
        response = self.send(self.buyer, f"returns/{pk}/approve/")
        self.assertEqual(response.status_code, 403)