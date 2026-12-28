from datetime import timedelta

from django.utils import timezone

from accounts.models import SellerProfile, SellerVerificationDocument
from auctions.models import AuctionStatusHistory
from bidding.services import place_bid
from catalog.models import ProductAttribute
from config.factories import MarketplaceTestCase
from orders.models import Order

PAGES = ["/seller/", "/seller/products/", "/seller/products/new/", "/seller/auctions/",
         "/seller/auctions/new/", "/seller/verification/"]


class SellerCase(MarketplaceTestCase):
    def html(self, url):
        return self.client.get(url).content.decode()

    def stats(self, response):
        return {s["label"]: s["value"] for s in response.context["stats"]}


class AccessTests(SellerCase):
    def test_login_and_onboarding_redirects(self):
        self.assertEqual(self.client.get("/seller/").status_code, 302)
        self.client.force_login(self.buyer)
        self.assertRedirects(self.client.get("/seller/"), "/seller/start/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/seller/start/").status_code, 200)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.get("/seller/start/"), "/seller/", fetch_redirect_response=False)

    def test_pages_render_for_a_seller(self):
        self.client.force_login(self.owner)
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 200, url)


class OverviewTests(SellerCase):
    def test_numbers_and_chart(self):
        live = self.make_auction("Live Lamp")
        self.make_auction("Soon Lamp", status="scheduled")
        self.make_auction("Pending Lamp", status="pending")
        order = self.make_order()
        Order.objects.filter(pk=order.pk).update(status="completed")
        place_bid(live, self.buyer, 1000)
        self.client.force_login(self.owner)
        response = self.client.get("/seller/")
        stats = self.stats(response)
        self.assertEqual(stats["Products"], 4)
        self.assertEqual(stats["Live auctions"], 1)
        self.assertEqual(stats["Scheduled"], 1)
        self.assertEqual(stats["Pending approval"], 1)
        self.assertEqual(stats["Sold"], 1)
        self.assertEqual(stats["Sales completed"], "Rs. 1,200")
        self.assertEqual(response.context["chart"]["bids"]["values"][-1], 1)

    def test_unapproved_seller_sees_a_banner(self):
        self.seller.verification_status = "pending"
        self.seller.save()
        self.client.force_login(self.owner)
        self.assertIn("awaiting approval", self.html("/seller/"))


class ProductPageTests(SellerCase):
    def test_list_and_edit_are_private(self):
        mine = self.make_auction("Mine Lamp").product
        other_seller = SellerProfile.objects.create(user=self.other, store_name="Two")
        theirs = self.make_auction("Theirs Lamp").product
        theirs.seller = other_seller
        theirs.save()
        self.client.force_login(self.owner)
        html = self.html("/seller/products/")
        self.assertIn("Mine Lamp", html)
        self.assertNotIn("Theirs Lamp", html)
        self.assertEqual(self.client.get(f"/seller/products/{mine.pk}/edit/").status_code, 200)
        self.assertEqual(self.client.get(f"/seller/products/{theirs.pk}/edit/").status_code, 404)

    def test_attribute_map_includes_global_and_category_attributes(self):
        ProductAttribute.objects.create(name="Color", data_type="text")
        ProductAttribute.objects.create(category=self.category, name="Storage", data_type="text")
        self.client.force_login(self.owner)
        names = {a["name"] for a in self.client.get("/seller/products/new/").context["attribute_map"][self.category.pk]}
        self.assertEqual(names, {"Color", "Storage"})

    def test_product_in_an_auction_is_locked(self):
        product = self.make_auction("Locked Lamp").product
        self.client.force_login(self.owner)
        self.assertIn("cannot be changed", self.html(f"/seller/products/{product.pk}/edit/"))


class AuctionPageTests(SellerCase):
    def test_actions_depend_on_the_state(self):
        draft = self.make_auction("Draft Lamp", status="draft")
        live = self.make_auction("Live Lamp")
        place_bid(live, self.buyer, 1000)
        self.client.force_login(self.owner)
        html = self.html("/seller/auctions/")
        self.assertIn(f"/api/auctions/{draft.pk}/submit/", html)
        self.assertIn(f"/api/auctions/{draft.pk}/cancel/", html)
        self.assertNotIn(f"/api/auctions/{live.pk}/cancel/", html)

    def test_rejection_reason_is_shown(self):
        rejected = self.make_auction("Bad Lamp", status="rejected")
        AuctionStatusHistory.objects.create(auction=rejected, new_status="rejected", reason="Add receipts")
        self.client.force_login(self.owner)
        self.assertIn("Add receipts", self.html("/seller/auctions/?tab=drafts"))

    def test_tabs_filter(self):
        self.make_auction("Draft Lamp", status="draft")
        self.make_auction("Live Lamp")
        self.client.force_login(self.owner)
        html = self.html("/seller/auctions/?tab=live")
        self.assertIn("Live Lamp", html)
        self.assertNotIn("Draft Lamp", html)

    def test_only_drafts_can_be_edited(self):
        draft = self.make_auction("Draft Lamp", status="draft")
        live = self.make_auction("Live Lamp")
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(f"/seller/auctions/{draft.pk}/edit/").status_code, 200)
        self.assertRedirects(self.client.get(f"/seller/auctions/{live.pk}/edit/"), "/seller/auctions/", fetch_redirect_response=False)
        SellerProfile.objects.create(user=self.other, store_name="Two")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/seller/auctions/{draft.pk}/edit/").status_code, 404)


class VerificationPageTests(SellerCase):
    def test_documents_are_listed(self):
        SellerVerificationDocument.objects.bulk_create([
            SellerVerificationDocument(seller=self.seller, document_type="CNIC",
                                       document_file="verification/id.pdf", status="rejected",
                                       admin_note="Image is blurry")
        ])
        self.client.force_login(self.owner)
        html = self.html("/seller/verification/")
        self.assertIn("CNIC", html)
        self.assertIn("Image is blurry", html)