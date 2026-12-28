from datetime import timedelta

from django.utils import timezone

from accounts.models import Address
from auctions.models import Auction
from bidding.models import Bid
from bidding.services import place_bid
from catalog.models import DigitalAsset, DigitalAssetVersion, Product
from config.factories import MarketplaceTestCase
from orders import payments
from orders.models import Order
from orders.services import create_order
from promotions.models import Coupon
from promotions.services import apply_coupon
from web import buyer

PAGES = ["/buyer/", "/buyer/bids/", "/buyer/won/", "/buyer/watchlist/",
         "/buyer/orders/", "/buyer/addresses/"]


class BuyerCase(MarketplaceTestCase):
    def html(self, url):
        return self.client.get(url).content.decode()

    def fresh(self, order):
        return Order.objects.get(pk=order.pk)

    def digital_order(self):
        product = Product.objects.create(
            seller=self.seller, category=self.category, name="Ebook",
            description="Test item", product_type="digital",
        )
        asset = DigitalAsset.objects.create(product=product, title="Book")
        version = DigitalAssetVersion.objects.bulk_create([
            DigitalAssetVersion(asset=asset, version_number=1, file="digital_assets/b.pdf")
        ])[0]
        asset.current_version = version
        asset.save()
        now = timezone.now()
        auction = Auction.objects.create(
            product=product, seller=self.seller, title="Ebook", status="sold",
            starting_price=1000, minimum_increment=100, winner=self.buyer,
            start_at=now - timedelta(days=2), end_at=now - timedelta(days=1),
        )
        return create_order(auction, 1000)


class AccessTests(BuyerCase):
    def test_pages_need_login(self):
        for url in PAGES:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/login/?next=", response["Location"])

    def test_pages_render_for_a_member(self):
        self.client.force_login(self.buyer)
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 200, url)


class BidTests(BuyerCase):
    def test_bid_states(self):
        leading = self.make_auction("Leading Lamp")
        outbid = self.make_auction("Outbid Lamp")
        place_bid(leading, self.buyer, 1000)
        place_bid(outbid, self.buyer, 1000)
        place_bid(outbid, self.other, 1100)
        states = {r["auction"].title: r["state"] for r in buyer.bid_rows(self.buyer)}
        self.assertEqual(states, {"Leading Lamp": "leading", "Outbid Lamp": "outbid"})

    def test_finished_bids_are_won_or_lost(self):
        now = timezone.now()
        times = {"start_at": now - timedelta(hours=3), "end_at": now - timedelta(hours=1)}
        won = self.make_auction("Won Lamp", status="sold", winner=self.buyer, **times)
        lost = self.make_auction("Lost Lamp", status="sold", winner=self.other, **times)
        for auction in (won, lost):
            Bid.objects.create(auction=auction, bidder=self.buyer, amount=1000)
        states = {r["auction"].title: r["state"] for r in buyer.bid_rows(self.buyer)}
        self.assertEqual(states, {"Won Lamp": "won", "Lost Lamp": "lost"})

    def test_tabs_filter_rows(self):
        a, b = self.make_auction("Leading Lamp"), self.make_auction("Outbid Lamp")
        place_bid(a, self.buyer, 1000)
        place_bid(b, self.buyer, 1000)
        place_bid(b, self.other, 1100)
        self.client.force_login(self.buyer)
        html = self.html("/buyer/bids/?tab=outbid")
        self.assertIn("Outbid Lamp", html)
        self.assertNotIn("Leading Lamp", html)

    def test_overview_counts_and_outbid_prompt(self):
        a = self.make_auction("Outbid Lamp")
        place_bid(a, self.buyer, 1000)
        place_bid(a, self.other, 1100)
        self.client.force_login(self.buyer)
        html = self.html("/buyer/")
        self.assertIn("You were outbid", html)
        self.assertIn(f"/auctions/{a.pk}/bid/", html)


class WatchlistTests(BuyerCase):
    def test_lists_only_watched_auctions(self):
        mine = self.make_auction("Watched Lamp")
        self.make_auction("Other Lamp")
        self.buyer.watchlist.create(auction=mine)
        self.client.force_login(self.buyer)
        html = self.html("/buyer/watchlist/")
        self.assertIn("Watched Lamp", html)
        self.assertNotIn("Other Lamp", html)


class StepTests(BuyerCase):
    def test_next_step_follows_the_order(self):
        order = self.make_order()
        self.assertEqual(buyer.next_step(self.fresh(order))[0], "Choose how you will pay")
        payments.choose_payment_method(order, self.buyer, "cash_on_delivery")
        self.assertEqual(buyer.next_step(self.fresh(order)), ("Waiting for the seller to confirm", "wait"))
        for status, text in [("delivered", "Pay the seller in cash"),
                             ("completed", "Leave a review"),
                             ("disputed", "A dispute is open")]:
            Order.objects.filter(pk=order.pk).update(status=status)
            self.assertEqual(buyer.next_step(self.fresh(order))[0], text)

    def test_stepper(self):
        order = self.make_order()
        modes = [m for _, m in buyer.build_steps(self.fresh(order))]
        self.assertEqual(modes, ["done", "current", "todo", "todo", "todo", "todo"])
        Order.objects.filter(pk=order.pk).update(status="completed")
        modes = [m for _, m in buyer.build_steps(self.fresh(order))]
        self.assertEqual(set(modes), {"done"})
        Order.objects.filter(pk=order.pk).update(status="cancelled")
        self.assertEqual(buyer.build_steps(self.fresh(order)), [])


class OrderPageTests(BuyerCase):
    def test_orders_are_private(self):
        order = self.make_order()
        url = f"/buyer/orders/{order.pk}/"
        self.client.force_login(self.buyer)
        self.assertIn(order.order_number, self.html("/buyer/orders/"))
        self.assertEqual(self.client.get(url).status_code, 200)
        for stranger in (self.other, self.owner):
            self.client.force_login(stranger)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertNotIn(order.order_number, self.html("/buyer/orders/"))

    def test_won_page_shows_the_next_step(self):
        self.make_order()
        self.client.force_login(self.buyer)
        self.assertIn("Choose how you will pay", self.html("/buyer/won/"))

    def test_payment_options_depend_on_product_type(self):
        physical = self.make_order()
        self.client.force_login(self.buyer)
        html = self.html(f"/buyer/orders/{physical.pk}/")
        self.assertIn('value="cash_on_delivery"', html)
        self.assertIn('value="cash_collection"', html)
        self.assertNotIn("in_person_cash", html)
        digital = self.digital_order()
        html = self.html(f"/buyer/orders/{digital.pk}/")
        self.assertIn('value="in_person_cash"', html)
        self.assertNotIn("cash_on_delivery", html)

    def test_coupon_form_disappears_once_used(self):
        now = timezone.now()
        Coupon.objects.create(
            code="SAVE10", discount_type="percentage", discount_value=10,
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1),
        )
        order = self.make_order()
        self.client.force_login(self.buyer)
        self.assertIn('name="code"', self.html(f"/buyer/orders/{order.pk}/"))
        apply_coupon(order, self.buyer, "SAVE10")
        html = self.html(f"/buyer/orders/{order.pk}/")
        self.assertNotIn('name="code"', html)
        self.assertIn("SAVE10", html)

    def test_address_form_only_while_payment_is_pending(self):
        address = Address.objects.create(
            user=self.buyer, label="Home", recipient_name="Buyer", phone_number="0300",
            address_line_1="Street 1", city="Lahore", country="Pakistan",
        )
        order = self.make_order()
        payments.choose_payment_method(order, self.buyer, "cash_on_delivery")
        self.client.force_login(self.buyer)
        url = f"/buyer/orders/{order.pk}/"
        self.assertIn(f"/api/orders/{order.pk}/address/", self.html(url))
        payments.set_delivery_address(order, self.buyer, address)
        payments.confirm_order(order, self.owner)
        html = self.html(url)
        self.assertNotIn("/address/", html)
        self.assertIn("Street 1", html)

    def test_review_and_return_forms_appear_after_completion(self):
        order = self.make_order()
        self.client.force_login(self.buyer)
        url = f"/buyer/orders/{order.pk}/"
        html = self.html(url)
        self.assertNotIn("/api/reviews/", html)
        self.assertNotIn("/return/", html)
        self.assertIn("Open a dispute", html)
        Order.objects.filter(pk=order.pk).update(status="completed")
        html = self.html(url)
        self.assertIn("/api/reviews/", html)
        self.assertIn(f"/api/orders/{order.pk}/return/", html)

    def test_digital_download_appears_after_cash_is_recorded(self):
        order = self.digital_order()
        payments.choose_payment_method(order, self.buyer, "in_person_cash")
        self.client.force_login(self.buyer)
        url = f"/buyer/orders/{order.pk}/"
        self.assertNotIn("/api/orders/downloads/", self.html(url))
        payments.record_cash(order, self.owner)
        self.assertIn("/api/orders/downloads/", self.html(url))


class AddressPageTests(BuyerCase):
    def test_only_own_addresses_are_listed(self):
        for user, city in ((self.buyer, "Lahore"), (self.other, "Quetta")):
            Address.objects.create(
                user=user, label="Home", recipient_name="X", phone_number="0300",
                address_line_1="Street 1", city=city, country="Pakistan",
            )
        self.client.force_login(self.buyer)
        html = self.html("/buyer/addresses/")
        self.assertIn("Lahore", html)
        self.assertNotIn("Quetta", html)