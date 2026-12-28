from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Count, Max
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from auctions.models import Auction
from bidding.models import Bid
from communications import services as comms
from communications.models import Message, NotificationPreference, Review
from orders.models import DigitalDeliveryAccess, Order
from search.models import SearchAlert

from .cards import card_queryset
from .detail import first_image, mask
from .templatetags.ui import pkr

NAV = [
    ("overview", "Overview", "grid", "/buyer/", True),
    ("bids", "My bids", "hammer", "/buyer/bids/", True),
    ("won", "Won auctions", "trophy", "/buyer/won/", True),
    ("watchlist", "Watchlist", "heart", "/buyer/watchlist/", True),
    ("orders", "Orders", "box-seam", "/buyer/orders/", True),
    ("messages", "Messages", "chat-dots", "/buyer/messages/", True),
    ("notifications", "Notifications", "bell", "/buyer/notifications/", True),
    ("searches", "Saved searches", "bookmark-star", "/buyer/searches/", True),
    ("reviews", "Reviews", "star", "/buyer/reviews/", True),
    ("addresses", "Addresses", "geo-alt", "/buyer/addresses/", True),
    ("settings", "Account settings", "gear", "/buyer/settings/", True),
]
STATE_LABELS = {
    "leading": "Leading", "outbid": "Outbid", "won": "Won", "lost": "Lost",
    "closed": "Closed", "cancelled": "Cancelled",
}
ACTIVE_ORDERS = ["pending_payment", "confirmed", "processing", "shipped", "delivered", "disputed"]
ORDER_TABS = [("all", "All"), ("active", "Active"), ("completed", "Completed"), ("cancelled", "Cancelled")]
BID_TABS = [("all", "All"), ("live", "Live"), ("outbid", "Outbid"), ("ended", "Ended")]
ADDRESS_FIELDS = [
    ("label", "Label (for example Home)", True), ("recipient_name", "Recipient name", True),
    ("phone_number", "Phone number", True), ("address_line_1", "Address line 1", True),
    ("address_line_2", "Address line 2", False), ("city", "City", True),
    ("state_or_region", "Province or region", False), ("postal_code", "Postal code", False),
    ("country", "Country", True),
]
DISPUTE_REASONS = [
    ("damaged", "Item arrived damaged"), ("not_as_described", "Not as described"),
    ("wrong_item", "Wrong item"), ("not_received", "Item not received"), ("other", "Something else"),
]


def nav_items(section, badges=None):
    badges = badges or {}
    return [
        {"key": key, "label": label, "icon": icon, "url": url, "ready": ready,
         "current": key == section, "badge": badges.get(key, 0)}
        for key, label, icon, url, ready in NAV
    ]


def badge_counts(user):
    return {
        "messages": Message.objects.filter(
            conversation__participants=user, is_read=False
        ).exclude(sender=user).count(),
        "notifications": user.notifications.filter(is_read=False).count(),
    }


# ---------- bids ----------

def bid_rows(user):
    now = timezone.now()
    auctions = (
        Auction.objects.filter(bids__bidder=user)
        .annotate(my_max=Max("bids__amount"), my_count=Count("bids"))
        .select_related("product__category").prefetch_related("product__images")
    )
    live_rows, other_rows = [], []
    for auction in auctions:
        live = auction.status == "active" and auction.end_at > now
        if live:
            state = "leading" if auction.my_max == auction.current_price else "outbid"
        elif auction.winner_id == user.pk:
            state = "won"
        elif auction.status == "sold":
            state = "lost"
        elif auction.status == "cancelled":
            state = "cancelled"
        else:
            state = "closed"
        row = {
            "id": auction.pk, "auction": auction, "live": live, "state": state,
            "label": STATE_LABELS[state], "image": first_image(auction.product),
            "my_max": auction.my_max, "my_count": auction.my_count,
            "price": auction.current_price, "end_at": auction.end_at,
        }
        (live_rows if live else other_rows).append(row)
    live_rows.sort(key=lambda r: r["end_at"])
    other_rows.sort(key=lambda r: r["id"], reverse=True)
    return live_rows + other_rows


def filter_bids(rows, tab):
    if tab == "live":
        return [r for r in rows if r["live"]]
    if tab == "outbid":
        return [r for r in rows if r["state"] == "outbid"]
    if tab == "ended":
        return [r for r in rows if not r["live"]]
    return rows


# ---------- orders ----------

def order_queryset(user):
    return (
        Order.objects.filter(buyer=user)
        .select_related("seller", "auction", "invoice", "review", "address", "shipment")
        .prefetch_related("items__product__images", "payments")
        .order_by("-created_at")
    )


def current_payment(order):
    return next((p for p in order.payments.all() if p.status != "cancelled"), None)


def is_digital(order):
    return any(item.product_type == "digital" for item in order.items.all())


def next_step(order):
    payment, digital, status = current_payment(order), is_digital(order), order.status
    if status == "pending_payment":
        if payment is None:
            return "Choose how you will pay", "action"
        if digital:
            return "Pay the seller in cash to unlock your download", "action"
        return "Waiting for the seller to confirm", "wait"
    if status in ("confirmed", "processing"):
        if payment and payment.method == "cash_collection":
            return "Arrange the hand-over with the seller", "action"
        return "Waiting for the seller to ship", "wait"
    if status == "shipped":
        return "Your order is on its way", "wait"
    if status == "delivered":
        return "Pay the seller in cash", "action"
    if status == "completed":
        if digital:
            return "Your download is ready", "done"
        if not hasattr(order, "review"):
            return "Leave a review", "action"
        return "All done", "done"
    if status == "disputed":
        return "A dispute is open", "wait"
    if status == "cancelled":
        return "This order was cancelled", "done"
    return "Processing", "wait"


def build_steps(order):
    if order.status in ("disputed", "cancelled"):
        return []
    payment, status = current_payment(order), order.status
    chosen = 1 if payment is None else 2
    if is_digital(order):
        labels = ["Won", "Payment method", "Cash payment", "Download ready"]
        current = {"pending_payment": chosen, "completed": 4}.get(status, 2)
    elif payment and payment.method == "cash_collection":
        labels = ["Won", "Payment method", "Seller confirms", "Hand-over", "Completed"]
        current = {"pending_payment": chosen, "confirmed": 3, "processing": 3,
                   "delivered": 4, "completed": 5}.get(status, 3)
    else:
        labels = ["Won", "Payment method", "Seller confirms", "Shipped", "Delivered", "Completed"]
        current = {"pending_payment": chosen, "confirmed": 3, "processing": 3,
                   "shipped": 4, "delivered": 5, "completed": 6}.get(status, 3)
    return [
        (label, "done" if i < current else "current" if i == current else "todo")
        for i, label in enumerate(labels)
    ]


def order_row(order):
    item = next(iter(order.items.all()), None)
    text, kind = next_step(order)
    return {
        "order": order,
        "title": item.product_name if item else order.order_number,
        "image": first_image(item.product) if item and item.product else "",
        "step": text, "kind": kind,
    }


def order_rows(user, tab="all"):
    rows = [order_row(o) for o in order_queryset(user)]
    if tab == "active":
        return [r for r in rows if r["order"].status in ACTIVE_ORDERS]
    if tab in ("completed", "cancelled"):
        return [r for r in rows if r["order"].status == tab]
    return rows


def order_context(user, order):
    status, digital = order.status, is_digital(order)
    payment = current_payment(order)
    redemption = order.redemptions.filter(coupon__isnull=False).select_related("coupon").first()
    methods = (
        [{"value": "in_person_cash", "label": "Pay in person (cash)",
          "hint": "Pay the seller in cash. Your download unlocks when they confirm."}]
        if digital else [
            {"value": "cash_on_delivery", "label": "Cash on delivery",
             "hint": f"Pay when it arrives. Delivery fee: {pkr(order.auction.delivery_fee)}."},
            {"value": "cash_collection", "label": "Cash on collection",
             "hint": "Collect it from the seller. No delivery fee."},
        ]
    )
    disputes = []
    for dispute in order.disputes.prefetch_related("messages__sender").order_by("-id"):
        messages = [
            {"who": "You" if m.sender_id == user.pk else
             order.seller.store_name if m.sender_id == order.seller.user_id else "BidSphere moderator",
             "text": m.message_text, "at": m.created_at}
            for m in dispute.messages.all()
        ]
        disputes.append({"obj": dispute, "messages": messages,
                         "open": dispute.status not in ("resolved", "rejected")})
    shipment = getattr(order, "shipment", None)
    open_dispute = any(d["open"] for d in disputes)
    returns = list(order.returns.all())
    return {
        "order": order, "items": list(order.items.all()), "digital": digital,
        "payment": payment, "step": next_step(order), "steps": build_steps(order),
        "methods": methods, "can_choose": status == "pending_payment",
        "redemption": redemption,
        "can_coupon": status == "pending_payment" and redemption is None,
        "address": getattr(order, "address", None),
        "addresses": list(user.addresses.all()) if not digital and status == "pending_payment" else [],
        "events": list(shipment.events.all()) if shipment else [],
        "shipment": shipment,
        "accesses": [
            {"name": a.order_item.product_name,
             "url": reverse("download", args=[a.access_token]), "count": a.download_count}
            for a in DigitalDeliveryAccess.objects.filter(
                order_item__order=order, is_active=True).select_related("order_item")
        ],
        "disputes": disputes,
        "can_dispute": status not in ("cancelled", "disputed") and not open_dispute,
        "dispute_reasons": DISPUTE_REASONS,
        "returns": returns,
        "can_return": status == "completed" and not digital
            and not any(r.status != "rejected" for r in returns),
        "review": getattr(order, "review", None),
        "can_review": status == "completed" and not hasattr(order, "review"),
        "image": first_image(order.items.all()[0].product) if order.items.all() and order.items.all()[0].product else "",
    }


# ---------- overview ----------

def overview(user):
    now = timezone.now()
    rows = bid_rows(user)
    live = [r for r in rows if r["live"]]
    orders = [order_row(o) for o in order_queryset(user)]
    attention = [o for o in orders if o["kind"] == "action"]
    soon = card_queryset().filter(
        watchers__user=user, status="active", end_at__gt=now,
        end_at__lte=now + timedelta(hours=24),
    ).count()
    unread_messages = Message.objects.filter(
        conversation__participants=user, is_read=False
    ).exclude(sender=user).count()
    return {
        "stats": [
            {"label": "Active bids", "value": len(live), "icon": "hammer", "url": "/buyer/bids/?tab=live"},
            {"label": "Leading", "value": sum(r["state"] == "leading" for r in live), "icon": "trophy", "url": "/buyer/bids/?tab=live"},
            {"label": "Watched, ending in 24h", "value": soon, "icon": "alarm", "url": "/buyer/watchlist/"},
            {"label": "Orders needing you", "value": len(attention), "icon": "box-seam", "url": "/buyer/orders/?tab=active"},
            {"label": "Unread messages", "value": unread_messages, "icon": "chat-dots", "url": "/buyer/messages/"},
        ],
        "attention": attention[:5],
        "outbid": [r for r in live if r["state"] == "outbid"][:5],
        "live": live[:5],
        "recent_bids": list(
            Bid.objects.filter(bidder=user).select_related("auction").order_by("-id")[:5]
        ),
    }

# ---------- part 2 ----------

PREFERENCES = [
    ("auction_updates", "Auction updates", "When an auction you watch starts, ends or is cancelled."),
    ("bid_updates", "Bid updates", "When you are outbid or someone bids on your auction."),
    ("order_updates", "Order updates", "Payment, delivery and dispute progress."),
    ("message_updates", "Messages", "When someone sends you a message."),
]
CONTACT_OPTIONS = [("", "No preference"), ("email", "Email"), ("phone", "Phone")]


def person_label(person):
    seller = getattr(person, "seller_profile", None)
    if seller:
        return seller.store_name
    return "BidSphere" if person.is_staff else mask(person)


def conversation_rows(user):
    rows = []
    conversations = user.conversations.prefetch_related("participants", "messages")
    for conversation in conversations.order_by("-updated_at"):
        others = [p for p in conversation.participants.all() if p.pk != user.pk]
        messages = list(conversation.messages.all())
        rows.append({
            "c": conversation,
            "with": ", ".join(person_label(p) for p in others) or "BidSphere",
            "last": messages[-1] if messages else None,
            "unread": sum(1 for m in messages if not m.is_read and m.sender_id != user.pk),
        })
    return rows


def thread_context(user, conversation):
    others = [p for p in conversation.participants.all() if p.pk != user.pk]
    link = ""
    if conversation.order_id and conversation.order.buyer_id == user.pk:
        link = f"/buyer/orders/{conversation.order_id}/"
    elif conversation.order_id and conversation.order.seller.user_id == user.pk:
        link = f"/seller/orders/{conversation.order_id}/"
    elif conversation.auction_id:
        link = f"/auctions/{conversation.auction_id}/"
    messages = list(comms.read_messages(conversation, user).select_related("sender"))
    return {
        "conversation": conversation, "link": link,
        "with": ", ".join(person_label(p) for p in others) or "BidSphere",
        "last_id": messages[-1].pk if messages else 0,
        "lines": [
            {"who": "You" if m.sender_id == user.pk else person_label(m.sender),
             "mine": m.sender_id == user.pk, "text": m.message_text, "at": m.created_at}
            for m in messages
        ],
    }


def notification_rows(user):
    rows = []
    for n in user.notifications.select_related("related_order__seller", "related_auction")[:50]:
        link = ""
        if n.related_order_id and n.related_order.buyer_id == user.pk:
            link = f"/buyer/orders/{n.related_order_id}/"
        elif n.related_order_id and n.related_order.seller.user_id == user.pk:
            link = f"/seller/orders/{n.related_order_id}/"
        elif n.related_auction_id:
            link = f"/auctions/{n.related_auction_id}/"
        rows.append({"n": n, "link": link})
    return rows


def search_rows(user):
    rows = []
    for search in user.saved_searches.select_related("category").order_by("-id"):
        params = {
            "q": search.query_text, "category": search.category_id or "",
            "type": search.product_type, "min": search.minimum_price or "",
            "max": search.maximum_price or "",
        }
        bits = [f"“{search.query_text}”"] if search.query_text else []
        if search.category:
            bits.append(search.category.name)
        if search.product_type:
            bits.append(search.product_type.title())
        if search.minimum_price is not None or search.maximum_price is not None:
            low = pkr(search.minimum_price) if search.minimum_price is not None else "any"
            high = pkr(search.maximum_price) if search.maximum_price is not None else "any"
            bits.append(f"{low} to {high}")
        rows.append({
            "search": search, "summary": " · ".join(bits) or "All auctions",
            "url": "/auctions/?" + urlencode({k: v for k, v in params.items() if v not in ("", None)}),
        })
    return rows


def search_alerts(user):
    alerts = list(
        SearchAlert.objects.filter(saved_search__user=user)
        .select_related("auction", "saved_search").order_by("-id")[:20]
    )
    fresh = [a.pk for a in alerts if not a.is_seen]
    SearchAlert.objects.filter(pk__in=fresh).update(is_seen=True)
    return [{"alert": a, "new": a.pk in fresh} for a in alerts if a.auction_id]


def review_data(user):
    waiting = [
        order_row(o)
        for o in order_queryset(user).filter(status="completed", review__isnull=True)
    ]
    given = [
        {"review": r, "reply": r.response.response_text if hasattr(r, "response") else ""}
        for r in Review.objects.filter(reviewer=user)
        .select_related("seller", "response", "order").order_by("-id")
    ]
    return {"waiting": waiting, "given": given}


def settings_data(user):
    preference, _ = NotificationPreference.objects.get_or_create(user=user)
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return {
        "profile": profile,
        "prefs": [
            {"name": name, "label": label, "hint": hint, "on": getattr(preference, name)}
            for name, label, hint in PREFERENCES
        ],
        "contact_options": CONTACT_OPTIONS,
    }