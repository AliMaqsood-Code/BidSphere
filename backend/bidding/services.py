from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from auctions.models import Auction, AuctionExtension

from .models import AutoBid, AutoBidExecution, Bid, BidderRestriction


def top_bid(auction):
    return auction.bids.order_by("-amount", "id").first()


def next_minimum(auction):
    if not auction.bids.exists():
        return auction.starting_price
    return auction.current_price + auction.minimum_increment


def is_restricted(auction, user):
    now = timezone.now()
    return BidderRestriction.objects.filter(
        Q(auction__isnull=True) | Q(auction=auction),
        Q(ends_at__isnull=True) | Q(ends_at__gt=now),
        user=user, is_active=True, starts_at__lte=now,
    ).exists()


def check_can_bid(auction, user):
    now = timezone.now()
    if auction.status != "active" or not (auction.start_at <= now < auction.end_at):
        raise ValidationError("This auction is not open for bidding.")
    if user.pk == auction.seller.user_id:
        raise PermissionDenied("Sellers cannot bid on their own auction.")
    if not user.is_active or is_restricted(auction, user):
        raise PermissionDenied("You are not allowed to bid.")


def record_bid(auction, user, amount, is_automatic=False):
    bid = Bid.objects.create(
        auction=auction, bidder=user, amount=amount, is_automatic=is_automatic
    )
    auction.current_price = amount
    auction.save(update_fields=["current_price", "updated_at"])
    return bid


def run_auto_bids(auction, trigger=None):
    while True:
        leader = top_bid(auction)
        minimum = next_minimum(auction)
        candidates = auction.auto_bids.filter(
            is_active=True, maximum_amount__gte=minimum
        ).order_by("-maximum_amount", "updated_at", "id")
        if leader:
            candidates = candidates.exclude(user=leader.bidder)
        rival = next(
            (a for a in candidates
             if a.user.is_active and not is_restricted(auction, a.user)),
            None,
        )
        if rival is None:
            return

        own = None
        if leader and leader.bidder.is_active and not is_restricted(auction, leader.bidder):
            own = AutoBid.objects.filter(
                auction=auction, user=leader.bidder, is_active=True
            ).first()

        chosen = rival
        if own and own.maximum_amount == rival.maximum_amount and (
            (own.updated_at, own.pk) < (rival.updated_at, rival.pk)
        ):
            # Tie: the earlier automatic bid wins
            chosen, amount = own, own.maximum_amount
        else:
            amount = minimum
            if own:
                amount = max(minimum, own.maximum_amount + auction.minimum_increment)
            amount = min(amount, rival.maximum_amount)

        bid = record_bid(auction, chosen.user, amount, is_automatic=True)
        AutoBidExecution.objects.create(
            auto_bid=chosen, triggering_bid=trigger, generated_bid=bid,
            attempted_amount=amount,
            status="limit_reached" if amount >= chosen.maximum_amount else "executed",
        )
        trigger = bid


def extend_if_needed(auction, bid):
    if not auction.extension_enabled:
        return
    remaining = auction.end_at - timezone.now()
    if remaining > timedelta(seconds=auction.extension_window_seconds):
        return
    if auction.extensions.count() >= auction.max_extensions:
        return
    previous = auction.end_at
    auction.end_at = previous + timedelta(seconds=auction.extension_seconds)
    auction.save(update_fields=["end_at", "updated_at"])
    AuctionExtension.objects.create(
        auction=auction, triggered_by_bid=bid, previous_end_at=previous,
        new_end_at=auction.end_at, extension_seconds=auction.extension_seconds,
    )


@transaction.atomic
def place_bid(auction, user, amount):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    check_can_bid(auction, user)
    minimum = next_minimum(auction)
    if amount < minimum:
        raise ValidationError(f"Bid must be at least {minimum}.")
    bid = record_bid(auction, user, amount)
    run_auto_bids(auction, bid)
    extend_if_needed(auction, bid)
    return bid


@transaction.atomic
def set_auto_bid(auction, user, maximum_amount):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    check_can_bid(auction, user)
    leader = top_bid(auction)
    leading = leader is not None and leader.bidder_id == user.pk
    minimum = auction.current_price if leading else next_minimum(auction)
    if maximum_amount < minimum:
        raise ValidationError(f"Maximum must be at least {minimum}.")
    auto_bid, _ = AutoBid.objects.update_or_create(
        auction=auction, user=user,
        defaults={"maximum_amount": maximum_amount, "is_active": True},
    )
    run_auto_bids(auction)
    new_leader = top_bid(auction)
    if new_leader and (leader is None or new_leader.pk != leader.pk):
        extend_if_needed(auction, new_leader)
    return auto_bid