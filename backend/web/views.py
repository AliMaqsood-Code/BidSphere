from datetime import timedelta
from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, When
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from auctions.models import Collection
from catalog.models import Brand, Product

from django.db.models import Avg, Count

from accounts.models import SellerProfile

from .detail import bid_context, detail_context, mask, page_auction

from .cards import card_data, card_queryset, watching_ids
from .queries import (
    PUBLIC, SORT_OPTIONS, STATUS_OPTIONS, TYPE_OPTIONS, browse_queryset,
    category_options, collection_tiles, cover_url, live_auctions, to_cards,
    top_sellers,
)


def safe_next(request):
    target = request.GET.get("next", "")
    allowed = url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return target if allowed and target.startswith("/") else "/"


def home(request):
    watching = watching_ids(request.user)
    live = live_auctions()
    featured = list(live.filter(is_featured=True).order_by("end_at")[:9])
    week = timezone.now() + timedelta(days=7)
    return render(request, "marketplace/home.html", {
        "hero": card_data(featured[0], watching) if featured else None,
        "ending": to_cards(live.filter(end_at__lte=week).order_by("end_at")[:4], watching),
        "collections": collection_tiles(3),
        "featured": to_cards(featured[1:9], watching),
        "newest": to_cards(live.order_by("-approved_at", "-id")[:8], watching),
        "physical": to_cards(
            live.filter(product__product_type="physical").order_by("end_at")[:4], watching),
        "digital": to_cards(
            live.filter(product__product_type="digital").order_by("end_at")[:4], watching),
        "sellers": top_sellers(),
    })


def browse(request):
    watching = watching_ids(request.user)
    queryset, filters = browse_queryset(request.GET)
    page = Paginator(queryset, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    active = sum(bool(filters[k]) for k in ("category", "type", "condition", "brand", "min", "max"))
    active += filters["status"] != "live"
    clear = "/auctions/" + (f"?{urlencode({'q': filters['q']})}" if filters["q"] else "")
    return render(request, "marketplace/browse.html", {
        "cards": to_cards(page, watching),
        "page_obj": page,
        "page_range": list(page.paginator.get_elided_page_range(
            page.number, on_each_side=1, on_ends=1)),
        "total": page.paginator.count,
        "filters": filters,
        "query_string": params.urlencode(),
        "categories": category_options(),
        "brands": Brand.objects.filter(is_active=True, products__isnull=False)
                       .distinct().order_by("name"),
        "conditions": Product.Condition.choices,
        "status_options": STATUS_OPTIONS,
        "type_options": TYPE_OPTIONS,
        "sort_options": SORT_OPTIONS,
        "active_filters": active,
        "clear_url": clear,
        "crumbs": [("Home", "/"), ("Auctions", "")],
    })


def collections(request):
    return render(request, "marketplace/collections.html", {
        "tiles": collection_tiles(),
        "crumbs": [("Home", "/"), ("Collections", "")],
    })


def collection_detail(request, slug):
    collection = get_object_or_404(Collection, slug=slug, is_active=True)
    rank = Case(
        When(status="active", then=0), When(status="scheduled", then=1),
        default=2, output_field=IntegerField(),
    )
    auctions = (
        card_queryset().filter(collections=collection, status__in=PUBLIC)
        .annotate(rank=rank).order_by("rank", "end_at")[:60]
    )
    return render(request, "marketplace/collection_detail.html", {
        "collection": collection,
        "cover": cover_url(collection),
        "cards": to_cards(auctions, watching_ids(request.user)),
        "crumbs": [("Home", "/"), ("Collections", "/collections/"), (collection.title, "")],
    })


def login_page(request):
    target = safe_next(request)
    if request.user.is_authenticated:
        return redirect(target)
    return render(request, "accounts/login.html", {"next_url": target})


def register_page(request):
    target = safe_next(request)
    if request.user.is_authenticated:
        return redirect(target)
    return render(request, "accounts/register.html", {"next_url": target})


def styleguide(request):
    now = timezone.now()

    def sample(number, title, status, price, bids, hours, kind="physical", category="Phones"):
        return {
            "id": 900000 + number, "url": "#", "title": title, "image": "",
            "alt": title, "category": category, "type": kind, "price": price,
            "bid_count": bids, "end_at": now + timedelta(hours=hours),
            "start_at": now + timedelta(hours=hours - 48), "status": status,
            "watching": number == 2, "seller": "TechHub Lahore", "demo": True,
        }

    cards = [
        sample(1, "iPhone 13 128GB, PTA approved", "active", 73000, 9, 50),
        sample(2, "Seiko 5 Automatic", "active", 16500, 3, 0.4, category="Watches"),
        sample(3, "Canon EOS 200D II", "scheduled", 30000, 0, 20, category="Cameras"),
        sample(4, "Python for Beginners (Ebook)", "sold", 600, 3, -5, "digital", "Ebooks"),
    ]
    statuses = [
        "draft", "pending", "rejected", "scheduled", "active",
        "ended", "sold", "unsold", "cancelled",
    ]
    tokens = ["bg", "surface", "card", "line", "text", "muted", "primary", "success", "danger", "navy"]
    return render(request, "marketplace/styleguide.html", {
        "cards": cards, "statuses": statuses, "tokens": tokens,
    })

def auction_detail(request, pk):
    auction, owner = page_auction(request.user, pk)
    return render(request, "auctions/detail.html", detail_context(request, auction, owner))


def bid_page(request, pk):
    if not request.user.is_authenticated:
        return redirect("/login/?" + urlencode({"next": request.path}))
    auction, _ = page_auction(request.user, pk)
    return render(request, "auctions/place_bid.html", bid_context(request.user, auction))


def seller_profile(request, pk):
    seller = get_object_or_404(
        SellerProfile.objects.select_related("user"),
        pk=pk, verification_status="approved", is_suspended=False,
    )
    reviews = [
        {"who": mask(r.reviewer), "rating": r.rating, "comment": r.comment,
         "created_at": r.created_at,
         "response": r.response.response_text if hasattr(r, "response") else ""}
        for r in seller.reviews.select_related("reviewer", "response")
                       .order_by("-created_at")[:20]
    ]
    stats = seller.reviews.aggregate(avg=Avg("rating"), n=Count("id"))
    active = live_auctions().filter(seller=seller).order_by("end_at")[:12]
    return render(request, "marketplace/seller_profile.html", {
        "seller": seller,
        "stats": stats,
        "reviews": reviews,
        "cards": to_cards(active, watching_ids(request.user)),
        "sold": seller.auctions.filter(status="sold").count(),
        "crumbs": [("Home", "/"), ("Sellers", ""), (seller.store_name, "")],
    })