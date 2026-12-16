from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from orders.models import Order

from .models import AdminActionLog, Dispute, DisputeMessage, UserReport

CLOSED = ("resolved", "rejected")


def require_admin(user):
    if not user.is_staff:
        raise PermissionDenied("Administrators only.")


def log_action(admin, action, target, description):
    return AdminActionLog.objects.create(
        admin_user=admin, action_type=action,
        target_model=type(target).__name__, target_object_id=str(target.pk),
        description=description,
    )


def is_party(order, user):
    return user.pk in (order.buyer_id, order.seller.user_id)


@transaction.atomic
def open_dispute(order, user, reason, description):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not is_party(order, user):
        raise PermissionDenied("This is not your order.")
    if order.status == "cancelled" or order.disputes.exclude(status__in=CLOSED).exists():
        raise ValidationError("A dispute cannot be opened for this order.")
    dispute = Dispute.objects.create(
        order=order, opened_by=user, reason=reason, description=description,
        previous_order_status=order.status,
    )
    order.status = "disputed"
    order.save()
    return dispute


def add_dispute_message(dispute, user, text, attachment=""):
    if not (user.is_staff or is_party(dispute.order, user)):
        raise PermissionDenied("You cannot post in this dispute.")
    if dispute.status in CLOSED:
        raise ValidationError("This dispute is closed.")
    message = DisputeMessage(
        dispute=dispute, sender=user, message_text=text, attachment=attachment
    )
    message.full_clean()
    message.save()
    return message


@transaction.atomic
def resolve_dispute(dispute, admin, resolution, rejected=False):
    require_admin(admin)
    dispute = Dispute.objects.select_for_update().get(pk=dispute.pk)
    if dispute.status in CLOSED:
        raise ValidationError("This dispute is already closed.")
    dispute.status = "rejected" if rejected else "resolved"
    dispute.resolution = resolution
    dispute.assigned_to = admin
    dispute.resolved_at = timezone.now()
    dispute.save()
    order = dispute.order
    order.status = dispute.previous_order_status
    order.save()
    log_action(admin, "resolve_dispute", dispute, resolution)
    return dispute


def report_user(reporter, reported, reason, details=""):
    if reporter.pk == reported.pk:
        raise ValidationError("You cannot report yourself.")
    if UserReport.objects.filter(
        reported_by=reporter, reported_user=reported, status="pending"
    ).exists():
        raise ValidationError("You already have a pending report.")
    return UserReport.objects.create(
        reported_by=reporter, reported_user=reported, reason=reason, details=details
    )


def review_user_report(report, admin, status):
    require_admin(admin)
    if status not in ("reviewed", "dismissed", "action_taken"):
        raise ValidationError("Invalid status.")
    report.status = status
    report.reviewed_by = admin
    report.reviewed_at = timezone.now()
    report.save()
    log_action(admin, "review_report", report, f"Marked {status}")
    return report