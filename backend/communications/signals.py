from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from auctions.models import AuctionStatusHistory
from bidding.models import Bid
from orders.models import Order

from .models import Message
from .services import notify


@receiver(post_save, sender=AuctionStatusHistory)
def auction_status_changed(sender, instance, created, **kwargs):
    status = instance.new_status
    if not created or status not in (
        "rejected", "scheduled", "active", "sold", "unsold", "cancelled"
    ):
        return
    auction = instance.auction
    users = {auction.seller.user}
    if status in ("active", "cancelled"):
        users.update(entry.user for entry in auction.watchers.all())
    for user in users:
        notify(
            user, "auction", f"Auction {status}",
            f"{auction.title} is now {status}.", auction=auction,
        )
    if status == "sold":
        notify(
            auction.winner, "auction", "You won",
            f"You won {auction.title}.", auction=auction,
        )


@receiver(post_save, sender=Bid)
def new_bid(sender, instance, created, **kwargs):
    if not created:
        return
    auction = instance.auction
    notify(
        auction.seller.user, "bid", "New bid",
        f"{auction.title} has a bid of {instance.amount}.", auction=auction,
    )
    previous = (
        auction.bids.exclude(pk=instance.pk).order_by("-amount", "id").first()
    )
    if previous and previous.bidder_id != instance.bidder_id:
        if instance.amount > previous.amount:
            notify(
                previous.bidder, "bid", "You were outbid",
                f"The bid on {auction.title} is now {instance.amount}.",
                auction=auction,
            )


@receiver(pre_save, sender=Order)
def remember_order_status(sender, instance, **kwargs):
    instance._old_status = (
        Order.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
        if instance.pk else None
    )


@receiver(post_save, sender=Order)
def order_status_changed(sender, instance, created, **kwargs):
    if created or instance._old_status == instance.status:
        return
    for user in (instance.buyer, instance.seller.user):
        notify(
            user, "order", "Order updated",
            f"{instance.order_number} is now {instance.get_status_display()}.",
            order=instance,
        )


@receiver(post_save, sender=Message)
def new_message(sender, instance, created, **kwargs):
    if not created:
        return
    others = instance.conversation.participants.exclude(pk=instance.sender_id)
    for user in others:
        notify(user, "message", "New message", instance.message_text[:100])

from moderation.models import DisputeMessage
from orders.models import CashPaymentConfirmation, ReturnRequest

from .models import Review, ReviewResponse


@receiver(post_save, sender=Review)
def new_review(sender, instance, created, **kwargs):
    if created:
        notify(instance.seller.user, "order", "New review",
               f"You received {instance.rating}/5.", order=instance.order)


@receiver(post_save, sender=ReviewResponse)
def new_response(sender, instance, created, **kwargs):
    if created:
        notify(instance.review.reviewer, "order", "Review response",
               instance.response_text[:100], order=instance.review.order)


@receiver(post_save, sender=CashPaymentConfirmation)
def cash_confirmed(sender, instance, created, **kwargs):
    if created:
        order = instance.payment.order
        notify(order.buyer, "order", "Payment confirmed",
               f"Cash received for {order.order_number}.", order=order)


@receiver(post_save, sender=ReturnRequest)
def return_changed(sender, instance, created, **kwargs):
    order = instance.order
    user = order.seller.user if created else order.buyer
    notify(user, "order", "Return request",
           f"{order.order_number}: {instance.status}.", order=order)


@receiver(post_save, sender=DisputeMessage)
def dispute_reply(sender, instance, created, **kwargs):
    if not created:
        return
    order = instance.dispute.order
    for user in (order.buyer, order.seller.user):
        if user.pk != instance.sender_id:
            notify(user, "message", "Dispute message",
                   instance.message_text[:100], order=order)