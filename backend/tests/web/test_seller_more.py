from accounts.models import Address, SellerProfile
from bidding.services import place_bid
from communications.models import Review, ReviewResponse
from config.factories import MarketplaceTestCase
from orders import payments
from orders.models import Order, ReturnRequest

PAGES = ["/seller/orders/", "/seller/bidding/", "/seller/reviews/", "/seller/profile/"]


class SellerMoreCase(MarketplaceTestCase):
    def html(self, url):
        return self.client.get(url).content.decode()

    def cod_order(self, until="chosen"):
        Address.objects.create(
            user=self.buyer, label="Home", recipient_name="Buyer", phone_number="0300",
            address_line_1="Street 1", city="Lahore", country="Pakistan", is_default=True,
        )
        order = self.make_order()
        payments.choose_payment_method(order, self.buyer, "cash_on_delivery")
        if until in ("confirmed", "shipped", "delivered"):
            payments.confirm_order(order, self.owner)
        if until in ("shipped", "delivered"):
            payments.ship_order(order, self.owner, "TCS", "123")
        if until == "delivered":
            payments.mark_delivered(order, self.owner)
        return order

    def detail(self, order):
        self.client.force_login(self.owner)
        return self.html(f"/seller/orders/{order.pk}/")


class AccessTests(SellerMoreCase):
    def test_pages_render_for_sellers_only(self):
        self.client.force_login(self.owner)
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.force_login(self.buyer)
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 302, url)


class OrderListTests(SellerMoreCase):
    def test_orders_are_grouped_by_the_next_action(self):
        order = self.make_order()
        self.client.force_login(self.owner)
        self.assertIn(order.order_number, self.html("/seller/orders/?tab=waiting"))
        self.assertNotIn(order.order_number, self.html("/seller/orders/?tab=todo"))
        payments.choose_payment_method(order, self.buyer, "cash_collection")
        self.assertIn(order.order_number, self.html("/seller/orders/?tab=todo"))
        Order.objects.filter(pk=order.pk).update(status="completed")
        self.assertIn(order.order_number, self.html("/seller/orders/?tab=done"))

    def test_orders_are_private_to_their_seller(self):
        order = self.make_order()
        url = f"/seller/orders/{order.pk}/"
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).status_code, 200)
        SellerProfile.objects.create(user=self.other, store_name="Two")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotIn(order.order_number, self.html("/seller/orders/?tab=all"))

    def test_overview_counts_orders_needing_action(self):
        self.cod_order("chosen")
        self.client.force_login(self.owner)
        response = self.client.get("/seller/")
        stats = {s["label"]: s["value"] for s in response.context["stats"]}
        self.assertEqual(stats["Orders needing action"], 1)
        self.assertIn("badge-count", response.content.decode())


class OrderActionTests(SellerMoreCase):
    def test_actions_follow_the_order_state(self):
        order = self.cod_order("chosen")
        pk = order.pk
        html = self.detail(order)
        self.assertIn(f"/api/orders/{pk}/confirm/", html)
        self.assertNotIn(f"/api/orders/{pk}/ship/", html)
        payments.confirm_order(order, self.owner)
        html = self.detail(order)
        self.assertIn(f"/api/orders/{pk}/ship/", html)
        self.assertNotIn(f"/api/orders/{pk}/confirm/", html)
        payments.ship_order(order, self.owner, "TCS", "123")
        html = self.detail(order)
        self.assertIn(f"/api/orders/{pk}/tracking/", html)
        self.assertIn(f"/api/orders/{pk}/delivered/", html)
        payments.mark_delivered(order, self.owner)
        html = self.detail(order)
        self.assertIn(f"/api/orders/{pk}/cash/", html)
        self.assertNotIn(f"/api/orders/{pk}/delivered/", html)

    def test_collection_orders_offer_a_hand_over(self):
        order = self.make_order()
        payments.choose_payment_method(order, self.buyer, "cash_collection")
        payments.confirm_order(order, self.owner)
        self.assertIn("Item handed over", self.detail(order))

    def test_digital_orders_go_straight_to_recording_cash(self):
        order = self.make_digital_order()
        payments.choose_payment_method(order, self.buyer, "in_person_cash")
        html = self.detail(order)
        self.assertIn(f"/api/orders/{order.pk}/cash/", html)
        self.assertNotIn(f"/api/orders/{order.pk}/confirm/", html)

    def test_return_buttons_follow_the_status(self):
        order = self.cod_order("delivered")
        Order.objects.filter(pk=order.pk).update(status="completed")
        item = ReturnRequest.objects.create(
            order=order, requested_by=self.buyer, reason="damaged", description="Broken"
        )
        html = self.detail(order)
        self.assertIn(f"/api/orders/returns/{item.pk}/approve/", html)
        item.status = "approved"
        item.save()
        self.assertIn(f"/api/orders/returns/{item.pk}/complete/", self.detail(order))


class OtherPageTests(SellerMoreCase):
    def test_bidding_page_hides_bidder_names(self):
        auction = self.make_auction("Live Lamp")
        place_bid(auction, self.buyer, 1000)
        self.client.force_login(self.owner)
        html = self.html("/seller/bidding/")
        self.assertIn("b***", html)
        self.assertNotIn(self.buyer.email, html)
        self.assertNotIn(f">{self.buyer.username}<", html)

    def test_reviews_can_be_answered_once(self):
        order = self.make_order()
        review = Review.objects.create(order=order, reviewer=self.buyer, seller=self.seller, rating=5, comment="Great")
        self.client.force_login(self.owner)
        self.assertIn(f"/api/reviews/{review.pk}/response/", self.html("/seller/reviews/"))
        ReviewResponse.objects.create(review=review, seller=self.seller, response_text="Thanks!")
        html = self.html("/seller/reviews/")
        self.assertNotIn(f"/api/reviews/{review.pk}/response/", html)
        self.assertIn("Thanks!", html)

    def test_profile_page_shows_the_store(self):
        self.client.force_login(self.owner)
        html = self.html("/seller/profile/")
        self.assertIn('value="Shop"', html)
        self.assertIn('id="logo-form"', html)