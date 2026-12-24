from datetime import timedelta

from django.utils import timezone

from accounts.models import User
from catalog.models import Category
from config.factories import MarketplaceTestCase
from promotions.models import Coupon


class AdminFormApiTests(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        boss = User.objects.create_superuser("boss", "boss@test.com", "pass12345")
        self.client.force_login(boss)

    def send(self, method, url, data):
        return getattr(self.client, method)(
            f"/api/admin/{url}", data, content_type="application/json"
        )

    def test_blank_optional_coupon_fields_become_null(self):
        now = timezone.now()
        response = self.send("post", "coupons/", {
            "code": "new5", "discount_type": "percentage", "discount_value": "5",
            "minimum_order_amount": "0", "maximum_discount": "", "usage_limit": "",
            "per_user_limit": "1", "starts_at": now.isoformat(),
            "ends_at": (now + timedelta(days=30)).isoformat(), "is_active": True,
        })
        self.assertEqual(response.status_code, 201)
        coupon = Coupon.objects.get(code="NEW5")
        self.assertIsNone(coupon.maximum_discount)
        self.assertIsNone(coupon.usage_limit)

    def test_category_parent_can_be_set_and_cleared(self):
        response = self.send("post", "categories/", {
            "name": "Lenses", "description": "", "parent_id": str(self.category.pk), "is_active": True,
        })
        self.assertEqual(response.status_code, 201)
        child = Category.objects.get(name="Lenses")
        self.assertEqual(child.parent_id, self.category.pk)
        self.send("patch", f"categories/{child.pk}/", {"parent_id": ""})
        child.refresh_from_db()
        self.assertIsNone(child.parent_id)