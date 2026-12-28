from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from config.factories import MarketplaceTestCase
from orders.payments import choose_payment_method

from promotions.models import Coupon
from promotions.services import apply_coupon


class CouponTests(MarketplaceTestCase):
    def make_coupon(self, **extra):
        now = timezone.now()
        data = {
            "code": "save10", "discount_type": "percentage", "discount_value": 10,
            "starts_at": now - timedelta(days=1), "ends_at": now + timedelta(days=1),
        }
        data.update(extra)
        return Coupon.objects.create(**data)

    def test_discount_updates_order_and_invoice(self):
        self.make_coupon()
        order = apply_coupon(self.make_order(), self.buyer, "SAVE10")
        self.assertEqual(order.total_amount, 1100)
        self.assertEqual(order.invoice.total_amount, 1100)

    def test_maximum_discount(self):
        self.make_coupon(maximum_discount=50)
        order = apply_coupon(self.make_order(), self.buyer, "save10")
        self.assertEqual(order.discount_amount, 50)

    def test_only_buyer_can_apply(self):
        self.make_coupon()
        with self.assertRaises(PermissionDenied):
            apply_coupon(self.make_order(), self.other, "save10")

    def test_expired_coupon(self):
        self.make_coupon(ends_at=timezone.now() - timedelta(minutes=1))
        with self.assertRaises(ValidationError):
            apply_coupon(self.make_order(), self.buyer, "save10")

    def test_one_coupon_per_order(self):
        self.make_coupon()
        order = apply_coupon(self.make_order(), self.buyer, "save10")
        with self.assertRaises(ValidationError):
            apply_coupon(order, self.buyer, "save10")

    def test_per_user_limit(self):
        self.make_coupon()
        apply_coupon(self.make_order("First"), self.buyer, "save10")
        with self.assertRaises(ValidationError):
            apply_coupon(self.make_order("Second"), self.buyer, "save10")

    def test_payment_amount_follows_discount(self):
        self.make_coupon()
        order = self.make_order()
        payment = choose_payment_method(order, self.buyer, "cash_collection")
        apply_coupon(order, self.buyer, "save10")
        payment.refresh_from_db()
        self.assertEqual(payment.amount, 900)