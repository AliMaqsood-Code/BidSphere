from datetime import timedelta

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from orders.models import Order

from .buyer import current_payment, is_digital

from auctions.models import Auction, AuctionStatusHistory
from bidding.models import Bid
from catalog.models import Category, ProductAttribute

from .detail import first_image, mask
from .templatetags.ui import pkr

NAV = [
    ("overview", "Overview", "grid", "/seller/", True),
    ("products", "Products", "box-seam", "/seller/products/", True),
    ("auctions", "Auctions", "hammer", "/seller/auctions/", True),
    ("orders", "Orders", "receipt", "/seller/orders/", True),
    ("bidding", "Bidding activity", "graph-up", "/seller/bidding/", True),
    ("messages", "Messages", "chat-dots", "/buyer/messages/", True),
    ("reviews", "Reviews", "star", "/seller/reviews/", True),
    ("verification", "Verification", "patch-check", "/seller/verification/", True),
    ("profile", "Store profile", "shop", "/seller/profile/", True),
    ("buyer", "Buyer dashboard", "person", "/buyer/", True),
]
GROUPS = {
    "drafts": ["draft", "rejected"], "pending": ["pending"], "scheduled": ["scheduled"],
    "live": ["active"], "closed": ["ended", "sold", "unsold", "cancelled"],
}
TABS = [("all", "All"), ("drafts", "Drafts"), ("pending", "Pending"),
        ("scheduled", "Scheduled"), ("live", "Live"), ("closed", "Closed")]
DOCUMENT_TYPES = ["CNIC", "Business registration", "Utility bill", "Other"]


def nav_items(section, badges=None):
    badges = badges or {}
    return [
        {"key": k, "label": l, "icon": i, "url": u, "ready": r,
         "current": k == section, "badge": badges.get(k, 0)}
        for k, l, i, u, r in NAV
    ]


def overview(seller):
    by = {
        row["status"]: row["n"]
        for row in seller.auctions.values("status").annotate(n=Count("id")).order_by("status")
    }
    sales = seller.orders.filter(status="completed").aggregate(v=Sum("total_amount"))["v"] or 0
    rating = seller.reviews.aggregate(v=Avg("rating"))["v"]
    todo = [r for r in order_rows(seller)[0] if r["kind"] == "action"]
    today = timezone.localdate()
    first = today - timedelta(days=13)
    rows = (
        Bid.objects.filter(auction__seller=seller, created_at__date__gte=first)
        .annotate(day=TruncDate("created_at")).values("day")
        .annotate(n=Count("id")).order_by("day")
    )
    counts = {r["day"]: r["n"] for r in rows}
    days = [first + timedelta(days=i) for i in range(14)]
    names = dict(Auction.Status.choices)
    return {
        "stats": [
            {"label": "Products", "value": seller.products.count(), "icon": "box-seam", "url": "/seller/products/"},
            {"label": "Orders needing action", "value": len(todo), "icon": "receipt", "url": "/seller/orders/?tab=todo"},
            {"label": "Live auctions", "value": by.get("active", 0), "icon": "broadcast", "url": "/seller/auctions/?tab=live"},
            {"label": "Scheduled", "value": by.get("scheduled", 0), "icon": "calendar-event", "url": "/seller/auctions/?tab=scheduled"},
            {"label": "Pending approval", "value": by.get("pending", 0), "icon": "hourglass-split", "url": "/seller/auctions/?tab=pending"},
            {"label": "Sold", "value": by.get("sold", 0), "icon": "bag-check", "url": "/seller/auctions/?tab=closed"},
            {"label": "Sales completed", "value": pkr(sales), "icon": "cash-coin", "url": ""},
            {"label": "Average rating", "value": f"{rating:.1f}" if rating else "—", "icon": "star", "url": ""},
        ],
        "chart": {
            "bids": {"labels": [d.strftime("%d %b") for d in days],
                     "values": [counts.get(d, 0) for d in days]},
            "status": {"labels": [names[k] for k in by], "values": list(by.values())},
        },
        "has_auctions": bool(by),
        "recent": [
            {"bid": b, "who": mask(b.bidder)}
            for b in Bid.objects.filter(auction__seller=seller)
            .select_related("auction", "bidder").order_by("-id")[:6]
        ],
        "attention": todo[:5],
    }


def product_rows(seller):
    products = (
        seller.products.select_related("category", "brand").prefetch_related("images")
        .annotate(
            auction_count=Count("auctions", distinct=True),
            file_count=Count("digital_assets", filter=Q(digital_assets__current_version__isnull=False), distinct=True),
        ).order_by("-created_at")
    )
    return [
        {"p": p, "image": first_image(p),
         "needs_file": p.product_type == "digital" and p.file_count == 0}
        for p in products
    ]


def attribute_map():
    parents = dict(Category.objects.values_list("pk", "parent_id"))
    attrs = list(ProductAttribute.objects.all())
    result = {}
    for category_id in parents:
        chain, current = {category_id}, parents[category_id]
        while current and current not in chain:
            chain.add(current)
            current = parents.get(current)
        result[category_id] = [
            {"id": a.pk, "name": a.name, "type": a.data_type, "required": a.is_required}
            for a in attrs if a.category_id is None or a.category_id in chain
        ]
    return result


def auction_rows(seller, tab="all"):
    auctions = list(
        seller.auctions.select_related("product").prefetch_related("product__images")
        .annotate(bid_count=Count("bids")).order_by("-id")
    )
    reasons = {}
    history = AuctionStatusHistory.objects.filter(
        auction__in=[a.pk for a in auctions], new_status="rejected"
    ).order_by("id")
    for item in history:
        reasons[item.auction_id] = item.reason
    rows = [{
        "a": a, "image": first_image(a.product),
        "reason": reasons.get(a.pk, "") if a.status == "rejected" else "",
        "can_edit": a.status in ("draft", "rejected"),
        "can_cancel": a.status in ("draft", "pending", "rejected", "scheduled")
        or (a.status == "active" and a.bid_count == 0),
    } for a in auctions]
    counts = {k: sum(r["a"].status in GROUPS[k] for r in rows) for k in GROUPS}
    counts["all"] = len(rows)
    if tab in GROUPS:
        rows = [r for r in rows if r["a"].status in GROUPS[tab]]
    return rows, counts

ORDER_TABS = [("todo", "To do"), ("waiting", "Waiting on others"), ("done", "Done"), ("all", "All")]
KIND_TAB = {"action": "todo", "wait": "waiting", "done": "done"}
NEEDS_ACTION = ["confirmed", "processing", "shipped", "delivered", "disputed"]


def seller_orders(seller):
    return (
        Order.objects.filter(seller=seller)
        .select_related("buyer", "auction", "invoice", "address", "shipment", "review")
        .prefetch_related("items__product__images", "payments", "returns")
        .order_by("-created_at")
    )


def todo_count(seller):
    orders = Order.objects.filter(seller=seller)
    return (
        orders.filter(status__in=NEEDS_ACTION).count()
        + orders.filter(status="pending_payment", payments__isnull=False).distinct().count()
    )


def seller_next(order):
    payment, digital, status = current_payment(order), is_digital(order), order.status
    if status == "pending_payment":
        if payment is None:
            return "Waiting for the buyer to choose a payment method", "wait"
        if digital:
            return "Record the cash payment to unlock the download", "action"
        return "Confirm the order", "action"
    if status in ("confirmed", "processing"):
        if payment and payment.method == "cash_collection":
            return "Hand the item over to the buyer", "action"
        return "Ship the order", "action"
    if status == "shipped":
        return "Mark it delivered when it arrives", "action"
    if status == "delivered":
        return "Record the cash you received", "action"
    if status == "completed":
        return "Completed", "done"
    if status == "disputed":
        return "A dispute is open. Reply to the buyer", "action"
    if status == "cancelled":
        return "Cancelled", "done"
    return "Processing", "wait"


def order_rows(seller, tab="all"):
    rows = []
    for order in seller_orders(seller):
        item = next(iter(order.items.all()), None)
        text, kind = seller_next(order)
        rows.append({
            "order": order, "step": text, "kind": kind, "who": mask(order.buyer),
            "title": item.product_name if item else order.order_number,
            "image": first_image(item.product) if item and item.product else "",
        })
    counts = {key: sum(KIND_TAB[r["kind"]] == key for r in rows) for key in ("todo", "waiting", "done")}
    counts["all"] = len(rows)
    if tab in counts and tab != "all":
        rows = [r for r in rows if KIND_TAB[r["kind"]] == tab]
    return rows, counts


def order_detail_context(order, user):
    payment, digital, status = current_payment(order), is_digital(order), order.status
    shipment = getattr(order, "shipment", None)
    method = payment.method if payment else ""
    disputes = []
    for dispute in order.disputes.prefetch_related("messages__sender").order_by("-id"):
        disputes.append({
            "obj": dispute,
            "open": dispute.status not in ("resolved", "rejected"),
            "messages": [
                {"who": "You" if m.sender_id == user.pk
                 else mask(order.buyer) if m.sender_id == order.buyer_id else "BidSphere moderator",
                 "text": m.message_text, "at": m.created_at}
                for m in dispute.messages.all()
            ],
        })
    return {
        "order": order, "items": list(order.items.all()), "digital": digital,
        "payment": payment, "step": seller_next(order), "buyer": mask(order.buyer),
        "address": getattr(order, "address", None), "shipment": shipment,
        "events": list(shipment.events.all()) if shipment else [],
        "can_confirm": status == "pending_payment" and payment is not None and not digital,
        "can_ship": status in ("confirmed", "processing") and method == "cash_on_delivery",
        "can_handover": status in ("confirmed", "processing") and method == "cash_collection",
        "can_track": status == "shipped",
        "can_cash": status == "delivered" or (status == "pending_payment" and digital and payment is not None),
        "disputes": disputes, "returns": list(order.returns.all()),
    }


def bidding_data(seller):
    from bidding.services import top_bid

    live = []
    for auction in seller.auctions.filter(status="active").annotate(bid_count=Count("bids")).order_by("end_at"):
        leader = top_bid(auction)
        live.append({"a": auction, "leader": mask(leader.bidder) if leader else "No bids"})
    feed = [
        {"bid": b, "who": mask(b.bidder)}
        for b in Bid.objects.filter(auction__seller=seller)
        .select_related("auction", "bidder").order_by("-id")[:30]
    ]
    return {"live": live, "feed": feed}