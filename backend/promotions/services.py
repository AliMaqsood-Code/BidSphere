from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from orders.models import Order

from .models import Coupon, PromotionRedemption


@transaction.atomic
def apply_coupon(order, user, code):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.buyer_id != user.pk:
        raise PermissionDenied("Only the buyer can apply a coupon.")
    if order.status != "pending_payment":
        raise ValidationError("Coupons can only be applied before payment.")

    coupon = Coupon.objects.select_for_update().filter(code=code.strip().upper()).first()
    now = timezone.now()
    if not coupon or not coupon.is_active or not coupon.starts_at <= now < coupon.ends_at:
        raise ValidationError("This coupon is not valid.")
    if order.subtotal < coupon.minimum_order_amount:
        raise ValidationError("The order is below the minimum amount.")
    if order.redemptions.filter(coupon__isnull=False).exists():
        raise ValidationError("A coupon is already applied to this order.")
    used = coupon.redemptions.count()
    if coupon.usage_limit is not None and used >= coupon.usage_limit:
        raise ValidationError("This coupon has been used up.")
    if coupon.redemptions.filter(user=user).count() >= coupon.per_user_limit:
        raise ValidationError("You have already used this coupon.")

    discount = coupon.discount_value
    if coupon.discount_type == "percentage":
        discount = order.subtotal * coupon.discount_value / 100
    if coupon.maximum_discount is not None:
        discount = min(discount, coupon.maximum_discount)
    discount = min(discount, order.subtotal).quantize(Decimal("0.01"))

    order.discount_amount = discount
    order.save()
    invoice = order.invoice
    invoice.discount_amount = discount
    invoice.total_amount = order.total_amount
    invoice.save()
    order.payments.filter(status="pending").update(amount=order.total_amount)
    PromotionRedemption.objects.create(
        coupon=coupon, user=user, order=order, discount_amount=discount
    )
    return order