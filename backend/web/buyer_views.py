from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, When
from django.shortcuts import get_object_or_404, render

from orders.models import Order
from communications.models import Conversation

from . import buyer
from .cards import card_queryset, watching_ids
from .queries import PUBLIC, to_cards
from .queries import category_options


def page(request, section, template, context=None):
    data = {
        "nav": buyer.nav_items(section, buyer.badge_counts(request.user)),
        "section": section,
    }
    data.update(context or {})
    return render(request, template, data)


@login_required
def overview(request):
    return page(request, "overview", "buyer/overview.html", buyer.overview(request.user))


@login_required
def bids(request):
    tab = request.GET.get("tab", "all")
    tab = tab if tab in dict(buyer.BID_TABS) else "all"
    rows = buyer.bid_rows(request.user)
    return page(request, "bids", "buyer/bids.html", {
        "rows": buyer.filter_bids(rows, tab), "tab": tab, "tabs": buyer.BID_TABS,
        "counts": {key: len(buyer.filter_bids(rows, key)) for key, _ in buyer.BID_TABS},
    })


@login_required
def won(request):
    rows = buyer.order_rows(request.user)
    return page(request, "won", "buyer/won.html", {"rows": rows})


@login_required
def watchlist(request):
    rank = Case(When(status="active", then=0), When(status="scheduled", then=1),
                default=2, output_field=IntegerField())
    auctions = (
        card_queryset().filter(watchers__user=request.user, status__in=PUBLIC)
        .annotate(rank=rank).order_by("rank", "end_at")
    )
    return page(request, "watchlist", "buyer/watchlist.html", {
        "cards": to_cards(auctions, watching_ids(request.user)),
    })


@login_required
def orders(request):
    tab = request.GET.get("tab", "all")
    tab = tab if tab in dict(buyer.ORDER_TABS) else "all"
    return page(request, "orders", "buyer/orders.html", {
        "rows": buyer.order_rows(request.user, tab), "tab": tab, "tabs": buyer.ORDER_TABS,
    })


@login_required
def order_detail(request, pk):
    order = get_object_or_404(buyer.order_queryset(request.user), pk=pk)
    return page(request, "orders", "buyer/order_detail.html",
                buyer.order_context(request.user, order))


@login_required
def addresses(request):
    return page(request, "addresses", "buyer/addresses.html", {
        "addresses": request.user.addresses.all(),
        "fields": buyer.ADDRESS_FIELDS,
        "names": [name for name, _, _ in buyer.ADDRESS_FIELDS],
    })

@login_required
def messages_page(request):
    return page(request, "messages", "buyer/messages.html",
                {"rows": buyer.conversation_rows(request.user)})


@login_required
def message_thread(request, pk):
    conversation = get_object_or_404(request.user.conversations, pk=pk)
    return page(request, "messages", "buyer/thread.html",
                buyer.thread_context(request.user, conversation))


@login_required
def notifications(request):
    return page(request, "notifications", "buyer/notifications.html",
                {"rows": buyer.notification_rows(request.user)})


@login_required
def searches(request):
    return page(request, "searches", "buyer/searches.html", {
        "rows": buyer.search_rows(request.user),
        "alerts": buyer.search_alerts(request.user),
        "categories": category_options(),
    })


@login_required
def reviews(request):
    return page(request, "reviews", "buyer/reviews.html", buyer.review_data(request.user))


@login_required
def settings_page(request):
    return page(request, "settings", "buyer/settings.html", buyer.settings_data(request.user))