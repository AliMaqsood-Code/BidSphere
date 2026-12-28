from auctions.services import change_status
from config.factories import MarketplaceTestCase

from search.models import SavedSearch, SearchAlert
from search.services import run_alerts


class SearchAlertTests(MarketplaceTestCase):
    def save_search(self, user=None, **extra):
        data = {"name": "Cameras", "query_text": "camera", "is_alert_enabled": True}
        data.update(extra)
        return SavedSearch.objects.create(user=user or self.buyer, **data)

    def activate(self):
        auction = self.make_auction(status="scheduled")
        return change_status(auction, "active")

    def test_match_creates_alert_and_notification(self):
        self.save_search()
        self.activate()
        self.assertIsNotNone(SearchAlert.objects.get().notification)

    def test_price_outside_range(self):
        self.save_search(maximum_price=500)
        self.activate()
        self.assertEqual(SearchAlert.objects.count(), 0)

    def test_disabled_alert(self):
        self.save_search(is_alert_enabled=False)
        self.activate()
        self.assertEqual(SearchAlert.objects.count(), 0)

    def test_no_duplicate_alert(self):
        self.save_search()
        run_alerts(self.activate())
        self.assertEqual(SearchAlert.objects.count(), 1)

    def test_seller_is_not_alerted(self):
        self.save_search(user=self.owner)
        self.activate()
        self.assertEqual(SearchAlert.objects.count(), 0)