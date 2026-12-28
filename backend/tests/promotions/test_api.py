from datetime import timedelta

from django.utils import timezone

from config.factories import MarketplaceTestCase

from promotions.models import Promotion


class PromotionApiTests(MarketplaceTestCase):
    def add(self, title, start=-1, end=1, active=True):
        now = timezone.now()
        Promotion.objects.create(
            title=title, created_by=self.admin, is_active=active,
            starts_at=now + timedelta(days=start),
            ends_at=now + timedelta(days=end),
        )

    def titles(self):
        results = self.client.get("/api/promotions/").json()["results"]
        return [item["title"] for item in results]

    def test_shows_running_promotion(self):
        self.add("Sale")
        self.assertEqual(self.titles(), ["Sale"])

    def test_hides_expired_and_future(self):
        self.add("Old", start=-3, end=-2)
        self.add("Later", start=2, end=3)
        self.assertEqual(self.titles(), [])

    def test_hides_inactive(self):
        self.add("Off", active=False)
        self.assertEqual(self.titles(), [])