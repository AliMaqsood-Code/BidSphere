from accounts.models import SellerProfile
from bidding.services import place_bid
from config.factories import MarketplaceTestCase


class SellerCancelTests(MarketplaceTestCase):
    def cancel(self, auction, user=None):
        self.client.force_login(user or self.owner)
        return self.client.post(
            f"/api/auctions/{auction.pk}/cancel/", {"reason": "Changed my mind"},
            content_type="application/json",
        )

    def test_draft_and_bidless_active_auctions_can_be_cancelled(self):
        for status in ("draft", "active"):
            auction = self.make_auction(status=status)
            self.assertEqual(self.cancel(auction).json()["status"], "cancelled")
            self.assertTrue(auction.status_history.filter(reason="Changed my mind").exists())

    def test_auction_with_bids_cannot_be_cancelled(self):
        auction = self.make_auction()
        place_bid(auction, self.buyer, 1000)
        self.assertEqual(self.cancel(auction).status_code, 400)

    def test_finished_auction_cannot_be_cancelled(self):
        auction = self.make_auction(status="sold", winner=self.buyer)
        self.assertEqual(self.cancel(auction).status_code, 400)

    def test_only_the_owner_can_cancel(self):
        SellerProfile.objects.create(user=self.other, store_name="Two")
        self.assertEqual(self.cancel(self.make_auction(), self.other).status_code, 404)