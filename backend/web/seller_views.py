from functools import wraps

from django.contrib import messages as flash
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Brand, Product
from catalog.views import LOCKED
from . import buyer as buyer_logic
from .detail import mask


from . import seller as logic
from .detail import first_image
from .queries import category_options


def seller_required(view):
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        profile = getattr(request.user, "seller_profile", None)
        if profile is None:
            return redirect("/seller/start/")
        request.seller = profile
        return view(request, *args, **kwargs)

    return wrapper


def page(request, section, template, context=None):
    badges = {
        "messages": buyer_logic.badge_counts(request.user)["messages"],
        "orders": logic.todo_count(request.seller),
    }
    data = {"nav": logic.nav_items(section, badges), "section": section, "seller": request.seller}
    data.update(context or {})
    return render(request, template, data)


@login_required
def start(request):
    if getattr(request.user, "seller_profile", None):
        return redirect("/seller/")
    return render(request, "seller/start.html")


@seller_required
def overview(request):
    return page(request, "overview", "seller/overview.html", logic.overview(request.seller))


@seller_required
def products(request):
    return page(request, "products", "seller/products.html", {"rows": logic.product_rows(request.seller)})


@seller_required
def product_form(request, pk=None):
    product = get_object_or_404(request.seller.products, pk=pk) if pk else None
    context = {
        "product": product, "categories": category_options(),
        "brands": Brand.objects.filter(is_active=True).order_by("name"),
        "conditions": Product.Condition.choices,
        "attribute_map": logic.attribute_map(), "values": {},
        "images": [], "assets": [], "locked": False, "is_new": "new" in request.GET,
    }
    if product:
        context["values"] = {v.attribute_id: v.value for v in product.attribute_values.all()}
        context["images"] = list(product.images.all())
        context["locked"] = product.auctions.filter(status__in=LOCKED).exists()
        context["assets"] = [
            {"asset": a, "versions": list(a.versions.order_by("-version_number"))}
            for a in product.digital_assets.all()
        ]
    return page(request, "products", "seller/product_form.html", context)


@seller_required
def auctions(request):
    tab = request.GET.get("tab", "all")
    tab = tab if tab in dict(logic.TABS) else "all"
    rows, counts = logic.auction_rows(request.seller, tab)
    return page(request, "auctions", "seller/auctions.html",
                {"rows": rows, "tab": tab, "tabs": logic.TABS, "counts": counts})


@seller_required
def auction_form(request, pk=None):
    auction = get_object_or_404(request.seller.auctions, pk=pk) if pk else None
    if auction and auction.status not in ("draft", "rejected"):
        flash.info(request, "Only drafts and rejected auctions can be edited.")
        return redirect("/seller/auctions/")
    products = request.seller.products.filter(is_active=True).order_by("name")
    return page(request, "auctions", "seller/auction_form.html", {
        "auction": auction, "products": products,
        "preselect": request.GET.get("product", ""),
    })


@seller_required
def verification(request):
    return page(request, "verification", "seller/verification.html", {
        "documents": request.seller.documents.order_by("-id"),
        "document_types": logic.DOCUMENT_TYPES,
    })

@seller_required
def orders(request):
    tab = request.GET.get("tab", "todo")
    tab = tab if tab in dict(logic.ORDER_TABS) else "todo"
    rows, counts = logic.order_rows(request.seller, tab)
    return page(request, "orders", "seller/orders.html",
                {"rows": rows, "tab": tab, "tabs": logic.ORDER_TABS, "counts": counts})


@seller_required
def order_detail(request, pk):
    order = get_object_or_404(logic.seller_orders(request.seller), pk=pk)
    return page(request, "orders", "seller/order_detail.html",
                logic.order_detail_context(order, request.user))


@seller_required
def bidding(request):
    return page(request, "bidding", "seller/bidding.html", logic.bidding_data(request.seller))


@seller_required
def reviews(request):
    items = (
        request.seller.reviews.select_related("reviewer", "response", "order")
        .order_by("-created_at")
    )
    rows = [{"review": r, "who": mask(r.reviewer),
             "reply": r.response.response_text if hasattr(r, "response") else ""} for r in items]
    return page(request, "reviews", "seller/reviews.html", {"rows": rows})


@seller_required
def profile(request):
    return page(request, "profile", "seller/profile.html")