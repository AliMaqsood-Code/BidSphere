from datetime import timedelta

from django.utils import timezone

from config.factories import MarketplaceTestCase

from auctions.models import AuctionQuestion


class AuctionApiTests(MarketplaceTestCase):
    def send(self, method, url, data=None):
        call = getattr(self.client, method)
        return call(
            f"/api/auctions/{url}", data or {}, content_type="application/json"
        )

    def test_seller_creates_draft(self):
        product = self.make_auction().product
        self.client.force_login(self.owner)
        now = timezone.now()
        response = self.send("post", "", {
            "product_id": product.pk, "title": "Again",
            "starting_price": "500", "minimum_increment": "50",
            "start_at": now.isoformat(),
            "end_at": (now + timedelta(days=1)).isoformat(),
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "draft")

    def test_pending_seller_cannot_submit(self):
        self.seller.verification_status = "pending"
        self.seller.save()
        auction = self.make_auction(status="draft")
        self.client.force_login(self.owner)
        self.assertEqual(self.send("post", f"{auction.pk}/submit/").status_code, 400)

    def test_approved_seller_can_submit(self):
        auction = self.make_auction(status="draft")
        self.client.force_login(self.owner)
        response = self.send("post", f"{auction.pk}/submit/")
        self.assertEqual(response.json()["status"], "pending")

    def test_list_shows_active_and_hides_reserve(self):
        self.make_auction("Live", reserve_price=5000)
        self.make_auction("Hidden", status="draft")
        results = self.client.get("/api/auctions/").json()["results"]
        self.assertEqual([r["title"] for r in results], ["Live"])
        self.assertNotIn("reserve_price", results[0])

    def test_draft_is_hidden_from_others(self):
        auction = self.make_auction(status="draft")
        response = self.client.get(f"/api/auctions/{auction.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_active_auction_cannot_be_edited(self):
        auction = self.make_auction()
        self.client.force_login(self.owner)
        response = self.send("patch", f"{auction.pk}/", {"title": "Changed"})
        self.assertEqual(response.status_code, 400)

    def test_bid_updates_price(self):
        auction = self.make_auction()
        self.client.force_login(self.buyer)
        response = self.send("post", f"{auction.pk}/bids/", {"amount": "1500"})
        self.assertEqual(response.status_code, 201)
        auction.refresh_from_db()
        self.assertEqual(auction.current_price, 1500)

    def test_bid_needs_login(self):
        auction = self.make_auction()
        response = self.send("post", f"{auction.pk}/bids/", {"amount": "1500"})
        self.assertEqual(response.status_code, 401)

    def test_invalid_amount(self):
        auction = self.make_auction()
        self.client.force_login(self.buyer)
        response = self.send("post", f"{auction.pk}/bids/", {"amount": "NaN"})
        self.assertEqual(response.status_code, 400)

    def test_history_hides_bidder_names(self):
        auction = self.make_auction()
        self.client.force_login(self.buyer)
        self.send("post", f"{auction.pk}/bids/", {"amount": "1000"})
        response = self.client.get(f"/api/auctions/{auction.pk}/bids/")
        self.assertEqual(response.json()["results"][0]["bidder"], "b***")

    def test_only_seller_can_answer(self):
        question = AuctionQuestion.objects.create(
            auction=self.make_auction(), asked_by=self.buyer, question_text="New?"
        )
        url = f"questions/{question.pk}/answer/"
        self.client.force_login(self.other)
        self.assertEqual(self.send("post", url, {"answer": "Yes"}).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.send("post", url, {"answer": "Yes"}).status_code, 201)