from accounts.models import Address
from config.factories import MarketplaceTestCase
from orders import payments


class TrackingTests(MarketplaceTestCase):
    def shipped_order(self, ship=True):
        Address.objects.create(
            user=self.buyer, label="Home", recipient_name="Buyer", phone_number="0300",
            address_line_1="Street 1", city="Lahore", country="Pakistan", is_default=True,
        )
        order = self.make_order()
        payments.choose_payment_method(order, self.buyer, "cash_on_delivery")
        payments.confirm_order(order, self.owner)
        if ship:
            payments.ship_order(order, self.owner, "TCS", "123")
        return order

    def track(self, order, user, status="in_transit"):
        self.client.force_login(user)
        return self.client.post(
            f"/api/orders/{order.pk}/tracking/",
            {"status": status, "location": "Lahore", "description": "Left the hub"},
            content_type="application/json",
        )

    def test_seller_adds_a_tracking_event(self):
        order = self.shipped_order()
        self.assertEqual(self.track(order, self.owner).status_code, 200)
        shipment = order.shipment
        shipment.refresh_from_db()
        self.assertEqual(shipment.status, "in_transit")
        self.assertEqual(shipment.events.count(), 2)

    def test_buyer_cannot_add_events(self):
        self.assertEqual(self.track(self.shipped_order(), self.buyer).status_code, 403)

    def test_order_must_be_shipped(self):
        self.assertEqual(self.track(self.shipped_order(ship=False), self.owner).status_code, 400)

    def test_unknown_status_is_rejected(self):
        self.assertEqual(self.track(self.shipped_order(), self.owner, "delivered").status_code, 400)