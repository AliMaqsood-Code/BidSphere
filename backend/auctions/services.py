from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Auction, AuctionStatusHistory

S = Auction.Status

ALLOWED = {
    S.DRAFT: {S.PENDING, S.CANCELLED},
    S.PENDING: {S.SCHEDULED, S.ACTIVE, S.REJECTED, S.CANCELLED},
    S.REJECTED: {S.PENDING, S.CANCELLED},
    S.SCHEDULED: {S.ACTIVE, S.CANCELLED},
    S.ACTIVE: {S.ENDED, S.CANCELLED},
    S.ENDED: {S.SOLD, S.UNSOLD},
}


@transaction.atomic
def change_status(auction, new_status, user=None, reason="", **extra):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    old_status = auction.status
    if new_status not in ALLOWED.get(old_status, set()):
        raise ValidationError(f"Cannot change from {old_status} to {new_status}.")
    auction.status = new_status
    for field, value in extra.items():
        setattr(auction, field, value)
    auction.full_clean()
    auction.save()
    AuctionStatusHistory.objects.create(
        auction=auction, old_status=old_status, new_status=new_status,
        changed_by=user, reason=reason,
    )
    return auction

def require_approved_seller(seller):
    if seller.is_suspended or seller.verification_status != "approved":
        raise ValidationError("The seller must be approved and not suspended.")

def submit_for_approval(auction, user):
    if user != auction.seller.user and not user.is_staff:
        raise PermissionDenied("This is not your auction.")
    product = auction.product
    require_approved_seller(auction.seller)
    if not product.is_active:
        raise ValidationError("The product is not active.")
    if product.product_type == "digital" and not product.digital_assets.filter(
        is_active=True, current_version__isnull=False
    ).exists():
        raise ValidationError("Add a digital file and set its current version first.")
    if auction.end_at <= timezone.now():
        raise ValidationError("The end time has already passed.")
    return change_status(auction, S.PENDING, user)


def approve(auction, admin):
    if not admin.is_staff:
        raise PermissionDenied("Only administrators can approve.")
    require_approved_seller(auction.seller)
    now = timezone.now()
    if auction.end_at <= now:
        raise ValidationError("The end time has already passed.")
    target = S.ACTIVE if auction.start_at <= now else S.SCHEDULED
    return change_status(auction, target, admin, approved_by=admin, approved_at=now)


def reject(auction, admin, reason):
    if not admin.is_staff:
        raise PermissionDenied("Only administrators can reject.")
    if not reason.strip():
        raise ValidationError("A rejection reason is required.")
    return change_status(auction, S.REJECTED, admin, reason)

def seller_cancel(auction, user, reason=""):
    if user.pk != auction.seller.user_id and not user.is_staff:
        raise PermissionDenied("This is not your auction.")
    if auction.bids.exists():
        raise ValidationError(
            "An auction with bids cannot be cancelled by the seller. Contact a moderator."
        )
    return change_status(auction, S.CANCELLED, user, reason or "Cancelled by seller")