from decimal import Decimal, InvalidOperation

from django.db.models import Avg, Count, Q
from django.utils import timezone

from accounts.models import SellerProfile
from auctions.models import Collection
from catalog.models import Category, Product

from .cards import card_data, card_queryset

PUBLIC = ["scheduled", "active", "ended", "sold", "unsold"]
STATUS_GROUPS = {
    "live": ["active"],
    "upcoming": ["scheduled"],
    "closed": ["ended", "sold", "unsold"],
}
SORTS = {
    "ending": ("end_at", "id"),
    "newest": ("-approved_at", "-id"),
    "price_low": ("current_price", "id"),
    "price_high": ("-current_price", "id"),
    "bids": ("-bid_count", "id"),
}
STATUS_OPTIONS = [("live", "Live"), ("upcoming", "Upcoming"), ("closed", "Closed")]
TYPE_OPTIONS = [("", "All"), ("physical", "Physical"), ("digital", "Digital")]
SORT_OPTIONS = [
    ("ending", "Ending soonest"), ("newest", "Newest"),
    ("price_low", "Price: low to high"), ("price_high", "Price: high to low"),
    ("bids", "Most bids"),
]


def to_int(value):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def parse_price(raw):
    try:
        amount = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError):
        return None
    return amount if amount.is_finite() and 0 <= amount < 10**10 else None


def live_auctions():
    return card_queryset().filter(status="active", end_at__gt=timezone.now())


def to_cards(items, watching):
    return [card_data(auction, watching) for auction in items]


def category_ids(category_id):
    found, frontier = [category_id], [category_id]
    for _ in range(3):
        frontier = list(
            Category.objects.filter(parent_id__in=frontier).values_list("pk", flat=True)
        )
        if not frontier:
            break
        found += frontier
    return found


def category_options():
    options = []
    top = Category.objects.filter(is_active=True, parent__isnull=True).order_by("name")
    for parent in top:
        options.append({"id": parent.pk, "name": parent.name, "depth": 0})
        children = Category.objects.filter(parent=parent, is_active=True).order_by("name")
        options += [{"id": c.pk, "name": c.name, "depth": 1} for c in children]
    return options


def browse_queryset(params):
    status = params.get("status", "live")
    if status not in STATUS_GROUPS:
        status = "live"
    queryset = card_queryset().filter(status__in=STATUS_GROUPS[status])
    if status == "live":
        queryset = queryset.filter(end_at__gt=timezone.now())

    text = params.get("q", "").strip()[:100]
    if text:
        queryset = queryset.filter(
            Q(title__icontains=text) | Q(product__name__icontains=text)
            | Q(product__brand__name__icontains=text)
            | Q(product__category__name__icontains=text)
        )
    category = to_int(params.get("category"))
    if category:
        queryset = queryset.filter(product__category_id__in=category_ids(category))
    kind = params.get("type", "")
    kind = kind if kind in ("physical", "digital") else ""
    if kind:
        queryset = queryset.filter(product__product_type=kind)
    condition = params.get("condition", "")
    condition = condition if condition in Product.Condition.values else ""
    if condition:
        queryset = queryset.filter(product__condition=condition)
    brand = to_int(params.get("brand"))
    if brand:
        queryset = queryset.filter(product__brand_id=brand)
    low, high = parse_price(params.get("min")), parse_price(params.get("max"))
    if low is not None:
        queryset = queryset.filter(current_price__gte=low)
    if high is not None:
        queryset = queryset.filter(current_price__lte=high)

    sort = params.get("sort", "")
    if sort not in SORTS:
        sort = "newest" if status == "closed" else "ending"
    filters = {
        "status": status, "q": text, "category": category or "", "type": kind,
        "condition": condition, "brand": brand or "", "sort": sort,
        "min": str(low) if low is not None else "",
        "max": str(high) if high is not None else "",
    }
    return queryset.order_by(*SORTS[sort]), filters


def first_image(auction):
    images = list(auction.product.images.all())
    image = next((i for i in images if i.is_primary), images[0] if images else None)
    return image.image.url if image else ""


def cover_url(collection):
    if collection.cover_image:
        return collection.cover_image.url
    first = (
        card_queryset().filter(collections=collection, status__in=PUBLIC)
        .order_by("end_at").first()
    )
    return first_image(first) if first else ""


def collection_tiles(limit=None):
    rows = (
        Collection.objects.filter(is_active=True)
        .annotate(count=Count("auctions", filter=Q(auctions__status__in=PUBLIC), distinct=True))
        .filter(count__gt=0)
    )
    return [
        {"title": c.title, "slug": c.slug, "count": c.count, "cover": cover_url(c)}
        for c in rows[:limit]
    ]


def top_sellers(limit=4):
    return list(
        SellerProfile.objects.filter(verification_status="approved", is_suspended=False)
        .annotate(avg=Avg("reviews__rating"), n=Count("reviews"))
        .filter(n__gt=0).order_by("-avg", "-n", "pk")[:limit]
    )