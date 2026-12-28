from functools import wraps

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import (
    CashPaymentConfirmation,
    DeliveryAddressSnapshot,
    DigitalDeliveryAccess,
    Order,
    Payment,
    PaymentStatusHistory,
    Shipment,
    ShipmentTrackingEvent,
)
from .services import ADDRESS_FIELDS


def locked_order(func):
    """Run in one transaction with a fresh, locked copy of the order."""

    @wraps(func)
    @transaction.atomic
    def wrapper(order, *args, **kwargs):
        order = Order.objects.select_for_update().get(pk=order.pk)
        return func(order, *args, **kwargs)

    return wrapper


def require_buyer(order, user):
    if order.buyer_id != user.pk:
        raise PermissionDenied("Only the buyer can do this.")


def require_seller(order, user):
    if order.seller.user_id != user.pk:
        raise PermissionDenied("Only the seller can do this.")


def require_status(order, status):
    if order.status != status:
        raise ValidationError(f"The order must be {status}, not {order.status}.")


def is_digital(order):
    return order.items.filter(product_type="digital").exists()


def current_payment(order):
    payment = order.payments.exclude(status="cancelled").first()
    if payment is None:
        raise ValidationError("Choose a payment method first.")
    return payment


def set_status(order, status):
    order.status = status
    order.save()


@locked_order
def set_delivery_address(order, user, address):
    require_buyer(order, user)
    require_status(order, "pending_payment")
    if address.user_id != user.pk:
        raise PermissionDenied("This is not your address.")
    if is_digital(order):
        raise ValidationError("Digital orders need no address.")
    DeliveryAddressSnapshot.objects.update_or_create(
        order=order,
        defaults={field: getattr(address, field) for field in ADDRESS_FIELDS},
    )
    return order


@locked_order
def choose_payment_method(order, user, method):
    require_buyer(order, user)
    require_status(order, "pending_payment")
    allowed = (
        ["in_person_cash"] if is_digital(order)
        else ["cash_on_delivery", "cash_collection"]
    )
    if method not in allowed:
        raise ValidationError("This payment method is not allowed for this order.")

    order.delivery_fee = (
        order.auction.delivery_fee if method == "cash_on_delivery" else 0
    )
    order.save()

    invoice = order.invoice
    invoice.delivery_fee = order.delivery_fee
    invoice.total_amount = order.total_amount
    invoice.save()

    payment = order.payments.exclude(status="cancelled").first()
    if payment is None:
        payment = Payment(order=order)
    payment.method = method
    payment.amount = order.total_amount
    payment.save()
    return payment


@locked_order
def confirm_order(order, user):
    require_seller(order, user)
    require_status(order, "pending_payment")
    method = current_payment(order).method
    if method == "in_person_cash":
        raise ValidationError("Digital orders are confirmed by recording cash.")
    if method == "cash_on_delivery" and not hasattr(order, "address"):
        raise ValidationError("The buyer must add a delivery address.")
    set_status(order, "confirmed")
    return order


@locked_order
def ship_order(order, user, carrier="", tracking=""):
    require_seller(order, user)
    require_status(order, "confirmed")
    if current_payment(order).method != "cash_on_delivery":
        raise ValidationError("Only delivery orders can be shipped.")
    now = timezone.now()
    shipment = Shipment.objects.create(
        order=order, carrier_name=carrier, tracking_number=tracking,
        status="shipped", shipped_at=now,
    )
    ShipmentTrackingEvent.objects.create(
        shipment=shipment, status="shipped", event_at=now, created_by=user
    )
    set_status(order, "shipped")
    return order


@locked_order
def mark_delivered(order, user):
    require_seller(order, user)
    method = current_payment(order).method
    if method == "cash_on_delivery":
        require_status(order, "shipped")
        now = timezone.now()
        shipment = order.shipment
        shipment.status = "delivered"
        shipment.delivered_at = now
        shipment.save()
        ShipmentTrackingEvent.objects.create(
            shipment=shipment, status="delivered", event_at=now, created_by=user
        )
    elif method == "cash_collection":
        require_status(order, "confirmed")
    else:
        raise ValidationError("Digital orders are not delivered this way.")
    set_status(order, "delivered")
    return order


def grant_access(order):
    for item in order.items.all():
        assets = item.product.digital_assets.filter(
            is_active=True, current_version__isnull=False
        ) if item.product else []
        if not assets:
            raise ValidationError("No digital file is available for this product.")
        for asset in assets:
            DigitalDeliveryAccess.objects.create(
                order_item=item, buyer=order.buyer,
                asset_version=asset.current_version,
            )


@locked_order
def record_cash(order, user, note=""):
    require_seller(order, user)
    payment = current_payment(order)
    digital = payment.method == "in_person_cash"
    require_status(order, "pending_payment" if digital else "delivered")
    if payment.status != "pending":
        raise ValidationError("This payment is not pending.")

    old_status = payment.status
    payment.status = "confirmed"
    payment.recorded_by = user
    payment.save()
    CashPaymentConfirmation.objects.create(
        payment=payment, confirmed_by=user, confirmation_note=note
    )
    PaymentStatusHistory.objects.create(
        payment=payment, old_status=old_status, new_status="confirmed",
        changed_by=user, note=note,
    )
    if digital:
        grant_access(order)
    set_status(order, "completed")
    return order


@transaction.atomic
def download_file(token, user):
    access = DigitalDeliveryAccess.objects.select_for_update().get(access_token=token)
    if access.buyer_id != user.pk:
        raise PermissionDenied("This download is not yours.")
    expired = access.expires_at and access.expires_at <= timezone.now()
    if not access.is_active or expired:
        raise PermissionDenied("This access is no longer active.")
    access.download_count = F("download_count") + 1
    access.last_downloaded_at = timezone.now()
    access.save(update_fields=["download_count", "last_downloaded_at"])
    return access.asset_version.file

@locked_order
def add_tracking(order, user, status, location="", description=""):
    require_seller(order, user)
    require_status(order, "shipped")
    if status not in ("in_transit", "update"):
        raise ValidationError("Choose In transit or Update.")
    shipment = order.shipment
    if status == "in_transit":
        shipment.status = "in_transit"
        shipment.save()
    ShipmentTrackingEvent.objects.create(
        shipment=shipment, status=status, location=location[:200],
        description=description, event_at=timezone.now(), created_by=user,
    )
    return order