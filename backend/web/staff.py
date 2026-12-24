from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from accounts.models import SellerProfile, User
from auctions.models import Auction, AuctionReport
from bidding.models import BidderRestriction
from catalog.models import Brand, Category
from promotions.models import Coupon, Promotion
from moderation.models import AdminActionLog, Dispute, UserReport
from orders.models import Order

from .detail import first_image
from .templatetags.ui import pkr

# key, label, icon, url, ready, administrators only
NAV = [
    ("overview", "Overview", "grid", "/staff/", True, False),
    ("auctions", "Auction approvals", "hammer", "/staff/auctions/", True, False),
    ("sellers", "Seller verification", "patch-check", "/staff/sellers/", True, False),
    ("reports", "Reports", "flag", "/staff/reports/", True, False),
    ("disputes", "Disputes", "shield-exclamation", "/staff/disputes/", True, False),
    ("restrictions", "Restrictions", "slash-circle", "/staff/restrictions/", True, False),
    ("users", "Users", "people", "/staff/users/", True, True),
    ("categories", "Categories", "diagram-3", "/staff/categories/", True, True),
    ("brands", "Brands", "tags", "/staff/brands/", True, True),
    ("promotions", "Promotions", "megaphone", "/staff/promotions/", True, True),
    ("coupons", "Coupons", "ticket-perforated", "/staff/coupons/", True, True),
    ("logs", "Activity log", "journal-text", "/staff/logs/", True, True),
]
AUCTION_GROUPS = {
    "pending": ["pending"], "live": ["active"], "scheduled": ["scheduled"],
    "rejected": ["rejected"], "closed": ["ended", "sold", "unsold", "cancelled"],
}
AUCTION_TABS = [("pending", "Pending approval"), ("live", "Live"), ("scheduled", "Scheduled"),
                ("rejected", "Rejected"), ("closed", "Closed"), ("all", "All")]
SELLER_TABS = [("pending", "To verify"), ("approved", "Approved"), ("rejected", "Rejected"),
               ("suspended", "Suspended"), ("all", "All")]
REPORT_TABS = [("pending", "To review"), ("handled", "Handled"), ("all", "All")]
DISPUTE_TABS = [("open", "Open"), ("closed", "Closed"), ("all", "All")]
SHOWN = [s for s in Auction.Status.values if s != "draft"]
DOC_STATE = {"approved": "completed", "rejected": "cancelled", "pending": "pending_payment"}


def queue_counts():
    return {
        "auctions": Auction.objects.filter(status="pending").count(),
        "sellers": SellerProfile.objects.filter(verification_status="pending").count(),
        "reports": UserReport.objects.filter(status="pending").count()
        + AuctionReport.objects.filter(status="pending").count(),
        "disputes": Dispute.objects.filter(status__in=["open", "under_review"]).count(),
    }


def nav_items(section, user, badges=None):
    badges = badges or {}
    return [
        {"key": k, "label": l, "icon": i, "url": u, "ready": r, "current": k == section,
         "badge": badges.get(k, 0)}
        for k, l, i, u, r, only_admin in NAV if user.is_superuser or not only_admin
    ]


def overview():
    counts = queue_counts()
    week = timezone.now() - timedelta(days=7)
    by = {r["status"]: r["n"] for r in Auction.objects.values("status").annotate(n=Count("id")).order_by("status")}
    sellers = SellerProfile.objects
    sales = Order.objects.filter(status="completed").aggregate(v=Sum("total_amount"))["v"] or 0
    today = timezone.localdate()
    first = today - timedelta(days=13)
    created = {
        r["day"]: r["n"]
        for r in Auction.objects.filter(created_at__date__gte=first)
        .annotate(day=TruncDate("created_at")).values("day").annotate(n=Count("id")).order_by("day")
    }
    days = [first + timedelta(days=i) for i in range(14)]
    names = dict(Auction.Status.choices)
    categories = list(
        Auction.objects.values("product__category__name").annotate(n=Count("id")).order_by("-n")[:6]
    )
    return {
        "stats": [
            {"label": "Registered users", "value": User.objects.count(), "icon": "people", "url": "",
             "sub": f"{User.objects.filter(date_joined__gte=week).count()} this week"},
            {"label": "Verified sellers", "value": sellers.filter(verification_status="approved").count(), "icon": "patch-check", "url": "/staff/sellers/?tab=approved"},
            {"label": "Sellers to verify", "value": counts["sellers"], "icon": "person-check", "url": "/staff/sellers/"},
            {"label": "Auctions to approve", "value": counts["auctions"], "icon": "hourglass-split", "url": "/staff/auctions/"},
            {"label": "Live auctions", "value": by.get("active", 0), "icon": "broadcast", "url": "/staff/auctions/?tab=live"},
            {"label": "Auctions sold", "value": by.get("sold", 0), "icon": "bag-check", "url": "/staff/auctions/?tab=closed"},
            {"label": "Open disputes", "value": counts["disputes"], "icon": "shield-exclamation", "url": "/staff/disputes/"},
            {"label": "Reports to review", "value": counts["reports"], "icon": "flag", "url": "/staff/reports/"},
            {"label": "Sales completed", "value": pkr(sales), "icon": "cash-coin", "url": ""},
        ],
        "chart": {
            "created": {"labels": [d.strftime("%d %b") for d in days], "values": [created.get(d, 0) for d in days]},
            "status": {"labels": [names[k] for k in by], "values": list(by.values())},
            "category": {"labels": [c["product__category__name"] for c in categories],
                         "values": [c["n"] for c in categories]},
        },
        "has_data": bool(by),
        "recent": AdminActionLog.objects.select_related("admin_user").order_by("-id")[:8],
    }


def auction_rows(tab, q=""):
    base = Auction.objects.filter(status__in=SHOWN)
    if q:
        base = base.filter(Q(title__icontains=q) | Q(seller__store_name__icontains=q))
    counts = {k: base.filter(status__in=v).count() for k, v in AUCTION_GROUPS.items()}
    counts["all"] = base.count()
    scoped = base if tab == "all" else base.filter(status__in=AUCTION_GROUPS[tab])
    order = "end_at" if tab in ("pending", "live", "scheduled") else "-id"
    auctions = (
        scoped.select_related("seller__user", "product").prefetch_related("product__images")
        .annotate(bid_count=Count("bids")).order_by(order)[:100]
    )
    return [{"a": a, "image": first_image(a.product)} for a in auctions], counts


def seller_rows(tab, q=""):
    base = SellerProfile.objects.select_related("user")
    if q:
        base = base.filter(Q(store_name__icontains=q) | Q(user__email__icontains=q))
    counts = {
        "pending": base.filter(verification_status="pending").count(),
        "approved": base.filter(verification_status="approved").count(),
        "rejected": base.filter(verification_status="rejected").count(),
        "suspended": base.filter(is_suspended=True).count(),
        "all": base.count(),
    }
    if tab == "suspended":
        scoped = base.filter(is_suspended=True)
    elif tab == "all":
        scoped = base
    else:
        scoped = base.filter(verification_status=tab)
    rows = scoped.annotate(
        doc_count=Count("documents", distinct=True),
        pending_docs=Count("documents", filter=Q(documents__status="pending"), distinct=True),
        auction_count=Count("auctions", distinct=True),
    ).order_by("-id")[:100]
    return list(rows), counts


def seller_detail(seller):
    return {
        "seller": seller,
        "documents": list(seller.documents.order_by("-id")),
        "doc_state": DOC_STATE,
        "facts": {
            "products": seller.products.count(), "auctions": seller.auctions.count(),
            "sold": seller.auctions.filter(status="sold").count(),
            "reviews": seller.reviews.count(),
        },
    }


def reports_data(tab):
    states = {"pending": ["pending"], "handled": ["reviewed", "dismissed", "action_taken"]}
    users = UserReport.objects.select_related("reported_user", "reported_by").order_by("-id")
    auctions = AuctionReport.objects.select_related("auction", "reported_by").order_by("-id")
    if tab in states:
        users, auctions = users.filter(status__in=states[tab]), auctions.filter(status__in=states[tab])
    return {"user_reports": list(users[:50]), "auction_reports": list(auctions[:50])}


def dispute_rows(tab):
    disputes = Dispute.objects.select_related("order__buyer", "order__seller", "opened_by").order_by("-id")
    if tab == "open":
        disputes = disputes.filter(status__in=["open", "under_review"])
    elif tab == "closed":
        disputes = disputes.filter(status__in=["resolved", "rejected"])
    return list(disputes[:100])


def dispute_context(dispute):
    order = dispute.order

    def role(user):
        if user.pk == order.buyer_id:
            return "Buyer"
        return "Seller" if user.pk == order.seller.user_id else "Moderator"

    return {
        "dispute": dispute, "order": order, "open": dispute.status in ("open", "under_review"),
        "buyer": order.buyer, "seller": order.seller,
        "messages": [
            {"who": f"{role(m.sender)} ({m.sender.email})", "text": m.message_text, "at": m.created_at}
            for m in dispute.messages.select_related("sender").order_by("id")
        ],
    }


def restriction_rows():
    return list(
        BidderRestriction.objects.filter(is_active=True)
        .select_related("user", "auction", "restricted_by").order_by("-id")
    )

USER_TABS = [("all", "All"), ("staff", "Staff"), ("sellers", "Sellers"), ("inactive", "Inactive")]
STATUS_CLASS = {"Active": "completed", "Upcoming": "pending_payment", "Expired": "cancelled",
                "Disabled": "cancelled", "Used up": "cancelled"}


def role_of(user):
    if user.is_superuser:
        return "Administrator"
    if user.is_staff:
        return "Moderator"
    return "Seller" if getattr(user, "seller_profile", None) else "Buyer"


def user_queryset(tab, q=""):
    users = User.objects.select_related("seller_profile").order_by("-id")
    if q:
        users = users.filter(
            Q(email__icontains=q) | Q(username__icontains=q)
            | Q(first_name__icontains=q) | Q(last_name__icontains=q)
        )
    counts = {
        "all": users.count(),
        "staff": users.filter(is_staff=True).count(),
        "sellers": users.filter(seller_profile__isnull=False).count(),
        "inactive": users.filter(is_active=False).count(),
    }
    if tab == "staff":
        users = users.filter(is_staff=True)
    elif tab == "sellers":
        users = users.filter(seller_profile__isnull=False)
    elif tab == "inactive":
        users = users.filter(is_active=False)
    return users, counts


def category_tree():
    categories = list(Category.objects.annotate(n=Count("products")).order_by("name"))
    children = {}
    for category in categories:
        children.setdefault(category.parent_id, []).append(category)
    rows = []

    def walk(parent_id, depth):
        if depth > 5:
            return
        for category in children.get(parent_id, []):
            rows.append({"c": category, "depth": depth})
            walk(category.pk, depth + 1)

    walk(None, 0)
    return rows, [{"id": c.pk, "name": c.name} for c in categories]


def brand_rows():
    return list(Brand.objects.annotate(n=Count("products")).order_by("name"))


def coupon_rows():
    now = timezone.now()
    rows = []
    for coupon in Coupon.objects.annotate(used=Count("redemptions")).order_by("-id"):
        if not coupon.is_active:
            status = "Disabled"
        elif coupon.usage_limit is not None and coupon.used >= coupon.usage_limit:
            status = "Used up"
        elif coupon.starts_at > now:
            status = "Upcoming"
        elif coupon.ends_at <= now:
            status = "Expired"
        else:
            status = "Active"
        rows.append({"c": coupon, "status": status, "cls": STATUS_CLASS[status]})
    return rows


def promotion_rows():
    now = timezone.now()
    rows = []
    for promotion in Promotion.objects.order_by("-id"):
        if not promotion.is_active:
            status = "Disabled"
        elif promotion.starts_at > now:
            status = "Upcoming"
        elif promotion.ends_at <= now:
            status = "Expired"
        else:
            status = "Active"
        rows.append({"p": promotion, "status": status, "cls": STATUS_CLASS[status]})
    return rows


def log_queryset(q=""):
    logs = AdminActionLog.objects.select_related("admin_user").order_by("-id")
    if q:
        logs = logs.filter(
            Q(action_type__icontains=q) | Q(description__icontains=q)
            | Q(target_model__icontains=q) | Q(admin_user__username__icontains=q)
        )
    return logs