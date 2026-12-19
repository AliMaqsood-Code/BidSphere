from bidding.services import place_bid
from config.factories import MarketplaceTestCase


class LiveEndpointTests(MarketplaceTestCase):
    def live(self, auction):
        return self.client.get(f"/api/auctions/{auction.pk}/live/")

    def test_numbers_and_standing(self):
        auction = self.make_auction()
        place_bid(auction, self.buyer, 1000)
        self.client.force_login(self.buyer)
        data = self.live(auction).json()
        self.assertEqual(data["bid_count"], 1)
        self.assertEqual(data["minimum_bid"], "1100.00")
        self.assertTrue(data["is_leading"])
        self.assertTrue(data["has_bid"])
        self.client.force_login(self.other)
        data = self.live(auction).json()
        self.assertFalse(data["is_leading"])
        self.assertFalse(data["has_bid"])

    def test_draft_is_hidden(self):
        auction = self.make_auction(status="draft")
        self.assertEqual(self.live(auction).status_code, 404)

    def test_bid_history_marks_your_own_bids(self):
        auction = self.make_auction()
        place_bid(auction, self.buyer, 1000)
        url = f"/api/auctions/{auction.pk}/bids/"
        self.client.force_login(self.buyer)
        self.assertTrue(self.client.get(url).json()["results"][0]["mine"])
        self.client.force_login(self.other)
        self.assertFalse(self.client.get(url).json()["results"][0]["mine"])