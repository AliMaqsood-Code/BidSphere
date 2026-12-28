from datetime import timedelta
import html as stdlib_html
from django.utils import timezone

from auctions.models import AuctionQuestion
from bidding.models import BidderRestriction
from bidding.services import place_bid, set_auto_bid
from catalog.models import Category, ProductAttribute, ProductAttributeValue
from communications.models import Review, ReviewResponse
from config.factories import MarketplaceTestCase


class PageCase(MarketplaceTestCase):
    def html(self, url):
        return self.client.get(url).content.decode()

    def detail(self, auction):
        return self.html(f"/auctions/{auction.pk}/")

    def section(self, html, section_id):
        return html.split(f'id="{section_id}"')[1].split("</section>")[0]

    def bid_url(self, auction):
        return f"/auctions/{auction.pk}/bid/"


class DetailTests(PageCase):
    def test_active_auction_page(self):
        auction = self.make_auction("Brass Lamp", reserve_price=5000)
        html = self.detail(auction)
        self.assertIn("Brass Lamp", html)
        self.assertIn(f'href="{self.bid_url(auction)}"', html)
        self.assertIn("Rs. 1,000", html)
        self.assertIn("Shop", html)
        self.assertIn("Reserve not yet met", html)
        self.assertNotIn("5,000", html)

    def test_draft_is_visible_only_to_its_owner(self):
        auction = self.make_auction("Draft Lamp", status="draft")
        self.assertEqual(self.client.get(f"/auctions/{auction.pk}/").status_code, 404)
        self.client.force_login(self.owner)
        html = self.detail(auction)
        self.assertIn("Only you and moderators", html)

    def test_cancelled_auction_explains_itself(self):
        auction = self.make_auction("Old Lamp", status="cancelled")
        html = self.detail(auction)
        self.assertIn("This auction was cancelled", html)
        self.assertNotIn(self.bid_url(auction), html)

    def test_scheduled_auction_cannot_be_bid_on(self):
        now = timezone.now()
        auction = self.make_auction(
            "Future Vase", status="scheduled",
            start_at=now + timedelta(hours=2), end_at=now + timedelta(hours=5),
        )
        html = self.detail(auction)
        self.assertIn("Bidding opens", html)
        self.assertNotIn(self.bid_url(auction), html)

    def test_sold_auction_shows_final_price_without_bid_button(self):
        now = timezone.now()
        auction = self.make_auction(
            "Sold Vase", status="sold", winner=self.buyer,
            start_at=now - timedelta(hours=3), end_at=now - timedelta(hours=1),
        )
        html = self.detail(auction)
        self.assertIn("Final price", html)
        self.assertIn("Sold. Bidding has closed", html)
        self.assertNotIn(self.bid_url(auction), html)

    def test_expired_active_auction_shows_closed(self):
        now = timezone.now()
        auction = self.make_auction(
            "Late Vase", start_at=now - timedelta(hours=3),
            end_at=now - timedelta(hours=1),
        )
        html = self.detail(auction)
        self.assertIn("Bidding closed", html)
        self.assertNotIn(self.bid_url(auction), html)

    def test_bid_history_hides_names_and_marks_your_bids(self):
        auction = self.make_auction()
        place_bid(auction, self.buyer, 1000)
        place_bid(auction, self.other, 1100)
        anonymous = self.section(self.detail(auction), "bids")
        self.assertIn("b***", anonymous)
        self.assertIn("o***", anonymous)
        self.assertNotIn("buyer", anonymous.replace("b***", ""))
        self.client.force_login(self.buyer)
        mine = self.section(self.detail(auction), "bids")
        self.assertIn(">You<", mine)

    def test_specifications_are_listed(self):
        auction = self.make_auction()
        attribute = ProductAttribute.objects.create(name="Finish", data_type="text")
        ProductAttributeValue.objects.create(
            product=auction.product, attribute=attribute, value="Maroon"
        )
        specs = self.section(self.detail(auction), "specs")
        self.assertIn("Finish", specs)
        self.assertIn("Maroon", specs)

    def test_similar_auctions_share_the_category(self):
        main = self.make_auction("Main Piece")
        self.assertNotIn('id="similar"', self.detail(main))
        self.make_auction("Twin Piece")
        self.make_auction("Foreign Piece", category=Category.objects.create(name="Other"))
        similar = self.section(self.detail(main), "similar")
        self.assertIn("Twin Piece", similar)
        self.assertNotIn("Foreign Piece", similar)
        self.assertNotIn("Main Piece", similar)

    def test_questions_and_forms(self):
        auction = self.make_auction()
        AuctionQuestion.objects.create(
            auction=auction, asked_by=self.buyer, question_text="Is it genuine?"
        )
        AuctionQuestion.objects.create(
            auction=auction, asked_by=self.buyer, question_text="Secret one",
            is_visible=False,
        )
        html = self.detail(auction)
        self.assertIn("Is it genuine?", html)
        self.assertNotIn("Secret one", html)
        self.assertIn("Log in to ask a question", html)
        self.client.force_login(self.other)
        self.assertIn('id="ask-form"', self.detail(auction))
        self.client.force_login(self.owner)
        owner_html = self.detail(auction)
        self.assertIn("data-answer-form", owner_html)
        self.assertNotIn('id="ask-form"', owner_html)

    def test_delivery_text_depends_on_product_type(self):
        physical = self.make_auction("Lamp")
        digital = self.make_auction("Ebook", product_type="digital", delivery_fee=0)
        self.assertIn("Rs. 200", self.section(self.detail(physical), "delivery"))
        self.assertIn("Delivered digitally", self.section(self.detail(digital), "delivery"))


class BidPageTests(PageCase):
    def test_anonymous_visitor_is_sent_to_log_in(self):
        auction = self.make_auction()
        response = self.client.get(self.bid_url(auction))
        self.assertRedirects(
            response, f"/login/?next=%2Fauctions%2F{auction.pk}%2Fbid%2F",
            fetch_redirect_response=False,
        )

    def test_member_sees_the_form_with_the_minimum(self):
        auction = self.make_auction()
        self.client.force_login(self.buyer)
        html = self.html(self.bid_url(auction))
        self.assertIn('id="bid-form"', html)
        self.assertIn('data-min="1000.00"', html)
        place_bid(auction, self.other, 1000)
        self.assertIn('data-min="1100.00"', self.html(self.bid_url(auction)))

    def test_blocked_cases_hide_the_form(self):
        now = timezone.now()
        mine = self.make_auction("Mine")
        closed = self.make_auction(
            "Closed", start_at=now - timedelta(hours=3), end_at=now - timedelta(hours=1)
        )
        future = self.make_auction(
            "Future", status="scheduled",
            start_at=now + timedelta(hours=2), end_at=now + timedelta(hours=4),
        )
        restricted = self.make_auction("Restricted")
        BidderRestriction.objects.create(user=self.buyer, reason="Abuse")
        cases = [
            (self.owner, mine, "your own auction"),
            (self.buyer, closed, "closed"),
            (self.buyer, future, "hasn't started"),
            (self.buyer, restricted, "can't place bids"),
        ]
        for user, auction, text in cases:
            self.client.force_login(user)
            html = self.html(self.bid_url(auction))
            self.assertIn(text, stdlib_html.unescape(html))
            self.assertNotIn('id="bid-form"', html)

    def test_existing_automatic_bid_is_shown(self):
        auction = self.make_auction()
        set_auto_bid(auction, self.buyer, 5000)
        self.client.force_login(self.buyer)
        html = self.html(self.bid_url(auction))
        self.assertIn("Rs. 5,000", html)
        self.assertIn("You are the highest bidder", html)


class SellerProfileTests(PageCase):
    def test_profile_shows_reviews_and_live_auctions(self):
        self.make_auction("Live Lamp")
        order = self.make_order()
        review = Review.objects.create(
            order=order, reviewer=self.buyer, seller=self.seller,
            rating=5, comment="Great seller",
        )
        ReviewResponse.objects.create(
            review=review, seller=self.seller, response_text="Thank you!"
        )
        html = self.html(f"/sellers/{self.seller.pk}/")
        self.assertIn("Live Lamp", html)
        self.assertIn("Great seller", html)
        self.assertIn("Thank you!", html)
        self.assertIn("5.0", html)
        self.assertIn("b***", html)

    def test_unapproved_or_suspended_sellers_are_hidden(self):
        url = f"/sellers/{self.seller.pk}/"
        self.assertEqual(self.client.get(url).status_code, 200)
        self.seller.is_suspended = True
        self.seller.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.seller.is_suspended = False
        self.seller.verification_status = "pending"
        self.seller.save()
        self.assertEqual(self.client.get(url).status_code, 404)