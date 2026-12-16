from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from .models import (
    Message,
    Notification,
    NotificationPreference,
    Review,
    ReviewResponse,
)


def notify(user, kind, title, message, auction=None, order=None):
    """kind is one of: auction, bid, order, message."""
    preference = NotificationPreference.objects.filter(user=user).first()
    if preference and not getattr(preference, f"{kind}_updates"):
        return None
    return Notification.objects.create(
        recipient=user, notification_type=kind, title=title, message=message,
        related_auction=auction, related_order=order,
    )


def require_participant(conversation, user):
    if not conversation.participants.filter(pk=user.pk).exists():
        raise PermissionDenied("You are not part of this conversation.")


@transaction.atomic
def send_message(conversation, sender, text):
    require_participant(conversation, sender)
    message = Message(conversation=conversation, sender=sender, message_text=text.strip())
    message.full_clean()
    message.save()
    conversation.save(update_fields=["updated_at"])
    return message


def read_messages(conversation, user):
    require_participant(conversation, user)
    conversation.messages.filter(is_read=False).exclude(sender=user).update(
        is_read=True, read_at=timezone.now()
    )
    return conversation.messages.all()


def create_review(order, user, rating, comment=""):
    review = Review(
        order=order, reviewer=user, seller=order.seller,
        rating=rating, comment=comment,
    )
    review.full_clean()
    review.save()
    return review


def respond_to_review(review, user, text):
    if review.seller.user_id != user.pk:
        raise PermissionDenied("Only the reviewed seller can respond.")
    response = ReviewResponse(review=review, seller=review.seller, response_text=text)
    response.full_clean()
    response.save()
    return response