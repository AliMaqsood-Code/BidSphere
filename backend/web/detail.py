from django.db.models import Avg, Count
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone

from auctions.models import Auction
from bidding.models import AutoBid
from bidding.services import is_restricted, next_minimum, top_bid

from .cards import watching_ids
from .queries import PUBLIC, live_auctions, to_cards

PAGE_STATUSES = PUBLIC + ["cancelled"]
REPORT_REASONS = [
    ("misleading", "Misleading photos or description"),
    ("fake", "Suspected counterfeit"),
    ("prohibited", "Prohibited item"),
    ("wrong_category", "Wrong category"),
    ("other", "Something else"),
]


def mask(user):
    return f"{user.username[:1]}***"


def page_auction(user, pk):
    auction = get_object_or_404(
        Auction.objects.select_related(
            "seller__user", "product__category", "product__brand"
        ),
        pk=pk,
    )
    owner = user.is_authenticated and (user.is_staff or user.pk == auction.seller.user_id)
    if auction.status not in PAGE_STATUSES and not owner:
        raise Http404
    return auction, owner


def standing(user, auction):
    if not user.is_authenticated:
        return ""
    leader = top_bid(auction)
    if leader and leader.bidder_id == user.pk:
        return "leading"
    return "outbid" if auction.bids.filter(bidder=user).exists() else ""


def first_image(product):
    images = list(product.images.all())
    image = next((i for i in images if i.is_primary), images[0] if images else None)
    return image.image.url if image else ""


def detail_context(request, auction, owner):
    user, now = request.user, timezone.now()
    product = auction.product
    seller_user = auction.seller.user
    bids = list(auction.bids.select_related("bidder")[:50])
    history = [
        {
            "bidder": "You" if user.is_authenticated and b.bidder_id == user.pk
            else mask(b.bidder),
            "mine": user.is_authenticated and b.bidder_id == user.pk,
            "amount": b.amount, "automatic": b.is_automatic, "created_at": b.created_at,
        }
        for b in bids
    ]
    bid_count = auction.bids.count()
    is_open = auction.status == "active" and auction.end_at > now
    similar = (
        live_auctions().filter(product__category=product.category)
        .exclude(pk=auction.pk).order_by("end_at")[:4]
    )
    reserve = auction.reserve_price
    return {
        "auction": auction,
        "product": product,
        "owner": owner,
        "hidden_state": auction.status not in PAGE_STATUSES,
        "is_seller": user.is_authenticated and user.pk == seller_user.pk,
        "is_open": is_open,
        "min_bid": next_minimum(auction),
        "images": [
            {"url": i.image.url, "alt": i.alt_text or auction.title}
            for i in product.images.all()
        ],
        "attributes": [
            {"name": v.attribute.name, "value": v.value}
            for v in product.attribute_values.select_related("attribute")
        ],
        "recent": history[:5],
        "more": history[5:],
        "bid_count": bid_count,
        "standing": standing(user, auction),
        "has_bid": user.is_authenticated and auction.bids.filter(bidder=user).exists(),
        "reserve_met": reserve is not None and bid_count > 0 and auction.current_price >= reserve,
        "seller_stats": auction.seller.reviews.aggregate(avg=Avg("rating"), n=Count("id")),
        "questions": auction.questions.filter(is_visible=True)
            .select_related("asked_by", "answer").order_by("-created_at"),
        "similar": to_cards(similar, watching_ids(user)),
        "watching": auction.pk in watching_ids(user),
        "reasons": REPORT_REASONS,
        "crumbs": [
            ("Home", "/"), ("Auctions", "/auctions/"),
            (product.category.name, f"/auctions/?category={product.category_id}"),
            (auction.title, ""),
        ],
    }


def bid_context(user, auction):
    now = timezone.now()
    blocked = ""
    if auction.status == "scheduled":
        blocked = "This auction hasn't started yet."
    elif auction.status != "active" or auction.end_at <= now:
        blocked = "Bidding is closed for this auction."
    elif user.pk == auction.seller.user_id:
        blocked = "You can't bid on your own auction."
    elif is_restricted(auction, user):
        blocked = "Your account can't place bids on this auction."
    return {
        "auction": auction,
        "image": first_image(auction.product),
        "blocked": blocked,
        "min_bid": next_minimum(auction),
        "bid_count": auction.bids.count(),
        "standing": standing(user, auction),
        "auto": AutoBid.objects.filter(auction=auction, user=user, is_active=True).first(),
        "crumbs": [
            ("Home", "/"), ("Auctions", "/auctions/"),
            (auction.title, f"/auctions/{auction.pk}/"), ("Place a bid", ""),
        ],
    }