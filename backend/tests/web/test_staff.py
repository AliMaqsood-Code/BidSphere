from accounts.models import SellerProfile, SellerVerificationDocument, User
from auctions.models import AuctionReport
from bidding.models import BidderRestriction
from config.factories import MarketplaceTestCase
from moderation import services
from moderation.models import UserReport
from web import staff

PAGES = ["/staff/", "/staff/auctions/", "/staff/sellers/", "/staff/reports/",
         "/staff/disputes/", "/staff/restrictions/"]


class StaffCase(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        self.boss = User.objects.create_superuser("boss", "boss@test.com", "pass12345")

    def html(self, url):
        return self.client.get(url).content.decode()

    def dispute(self):
        order = self.make_order()
        return services.open_dispute(order, self.buyer, "damaged", "Broken")


class AccessTests(StaffCase):
    def test_only_staff_get_in(self):
        self.assertEqual(self.client.get("/staff/").status_code, 302)
        self.client.force_login(self.buyer)
        for url in PAGES:
            response = self.client.get(url)
            self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.client.force_login(self.admin)
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_admin_only_links_are_hidden_from_moderators(self):
        self.client.force_login(self.admin)
        self.assertNotIn("<span>Coupons</span>", self.html("/staff/"))
        self.client.force_login(self.boss)
        html = self.html("/staff/")
        self.assertIn("<span>Coupons</span>", html)
        self.assertNotIn("Soon", html)


class OverviewTests(StaffCase):
    def test_counts_and_badges(self):
        self.make_auction("Pending Lamp", status="pending")
        SellerProfile.objects.create(user=self.other, store_name="Two")
        UserReport.objects.create(reported_user=self.other, reported_by=self.buyer, reason="spam")
        AuctionReport.objects.create(auction=self.make_auction("Live Lamp"), reported_by=self.buyer, reason="fake")
        self.dispute()
        self.assertEqual(staff.queue_counts(), {"auctions": 1, "sellers": 1, "reports": 2, "disputes": 1})
        self.client.force_login(self.admin)
        response = self.client.get("/staff/")
        stats = {s["label"]: s["value"] for s in response.context["stats"]}
        self.assertEqual(stats["Auctions to approve"], 1)
        self.assertEqual(stats["Reports to review"], 2)
        self.assertEqual(stats["Open disputes"], 1)
        badges = {i["key"]: i["badge"] for i in response.context["nav"]}
        self.assertEqual(badges["auctions"], 1)
        self.assertEqual(badges["reports"], 2)


class AuctionQueueTests(StaffCase):
    def test_actions_follow_the_status_and_drafts_stay_private(self):
        pending = self.make_auction("Pending Lamp", status="pending")
        live = self.make_auction("Live Lamp")
        self.make_auction("Draft Lamp", status="draft")
        self.client.force_login(self.admin)
        html = self.html("/staff/auctions/")
        self.assertIn(f"/api/admin/auctions/{pending.pk}/approve/", html)
        self.assertIn(f"/api/admin/auctions/{pending.pk}/reject/", html)
        self.assertNotIn("Live Lamp", html)
        live_html = self.html("/staff/auctions/?tab=live")
        self.assertIn(f"/api/admin/auctions/{live.pk}/cancel/", live_html)
        self.assertNotIn("Draft Lamp", self.html("/staff/auctions/?tab=all"))

    def test_search_filters_by_title_or_store(self):
        self.make_auction("Brass Lamp", status="pending")
        self.make_auction("Oak Chair", status="pending")
        self.client.force_login(self.admin)
        html = self.html("/staff/auctions/?q=lamp")
        self.assertIn("Brass Lamp", html)
        self.assertNotIn("Oak Chair", html)


class SellerQueueTests(StaffCase):
    def test_queue_tabs_and_detail(self):
        two = SellerProfile.objects.create(user=self.other, store_name="Two Store")
        SellerVerificationDocument.objects.bulk_create([
            SellerVerificationDocument(seller=two, document_type="CNIC", document_file="verification/id.pdf")
        ])
        document = two.documents.get()
        self.client.force_login(self.admin)
        queue = self.html("/staff/sellers/")
        self.assertIn("Two Store", queue)
        self.assertNotIn("Shop</strong>", queue)
        self.assertIn("1 to review", queue)
        detail = self.html(f"/staff/sellers/{two.pk}/")
        self.assertIn(f"/api/admin/documents/{document.pk}/file/", detail)
        self.assertIn(f"/api/admin/documents/{document.pk}/approve/", detail)
        self.assertIn(f"/api/admin/sellers/{two.pk}/approve/", detail)
        approved = self.html(f"/staff/sellers/{self.seller.pk}/")
        self.assertNotIn(f"/api/admin/sellers/{self.seller.pk}/approve/", approved)
        self.assertIn(f"/api/admin/sellers/{self.seller.pk}/suspend/", approved)

    def test_suspended_tab(self):
        self.seller.is_suspended = True
        self.seller.save()
        self.client.force_login(self.admin)
        self.assertIn("Shop", self.html("/staff/sellers/?tab=suspended"))


class ReportAndDisputeTests(StaffCase):
    def test_reports_show_actions_until_handled(self):
        report = UserReport.objects.create(reported_user=self.other, reported_by=self.buyer, reason="spam")
        self.client.force_login(self.admin)
        html = self.html("/staff/reports/")
        self.assertIn(f"/api/admin/reports/users/{report.pk}/dismiss/", html)
        self.assertIn("Restrict bidding", html)
        self.assertIn(f'{{"user_id": {self.other.pk}}}', html)
        services.review_user_report(report, self.admin, "dismissed")
        self.assertNotIn("Restrict bidding", self.html("/staff/reports/"))
        self.assertIn(self.other.email, self.html("/staff/reports/?tab=handled"))

    def test_dispute_detail_and_resolution_form(self):
        dispute = self.dispute()
        services.add_dispute_message(dispute, self.owner, "I will check.")
        self.client.force_login(self.admin)
        html = self.html(f"/staff/disputes/{dispute.pk}/")
        self.assertIn("Buyer (buyer@test.com)", html)
        self.assertIn("Seller (owner@test.com)", html)
        self.assertIn(f"/api/disputes/{dispute.pk}/resolve/", html)
        services.resolve_dispute(dispute, self.admin, "Refunded")
        html = self.html(f"/staff/disputes/{dispute.pk}/")
        self.assertNotIn(f"/api/disputes/{dispute.pk}/resolve/", html)
        self.assertIn("Refunded", html)
        self.assertNotIn(dispute.order.order_number, self.html("/staff/disputes/"))
        self.assertIn(dispute.order.order_number, self.html("/staff/disputes/?tab=closed"))

    def test_restrictions_list_only_active_ones(self):
        BidderRestriction.objects.create(user=self.buyer, reason="Fake bids")
        BidderRestriction.objects.create(user=self.other, reason="Old case", is_active=False)
        self.client.force_login(self.admin)
        html = self.html("/staff/restrictions/")
        self.assertIn("Fake bids", html)
        self.assertNotIn("Old case", html)