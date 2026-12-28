from functools import wraps

from django.contrib import messages as flash
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.core.paginator import Paginator

from accounts.models import SellerProfile
from moderation.models import Dispute

from . import staff as logic


def staff_required(view):
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            flash.error(request, "You don't have access to that page.")
            return redirect("/")
        return view(request, *args, **kwargs)

    return wrapper


def page(request, section, template, context=None):
    counts = logic.queue_counts()
    badges = {k: counts[k] for k in ("auctions", "sellers", "reports", "disputes")}
    data = {"nav": logic.nav_items(section, request.user, badges), "section": section}
    data.update(context or {})
    return render(request, template, data)


def tab_of(request, tabs, default):
    tab = request.GET.get("tab", default)
    return tab if tab in dict(tabs) else default


@staff_required
def overview(request):
    return page(request, "overview", "staff/overview.html", logic.overview())


@staff_required
def auctions(request):
    tab, q = tab_of(request, logic.AUCTION_TABS, "pending"), request.GET.get("q", "").strip()
    rows, counts = logic.auction_rows(tab, q)
    return page(request, "auctions", "staff/auctions.html",
                {"rows": rows, "tab": tab, "tabs": logic.AUCTION_TABS, "counts": counts, "q": q})


@staff_required
def sellers(request):
    tab, q = tab_of(request, logic.SELLER_TABS, "pending"), request.GET.get("q", "").strip()
    rows, counts = logic.seller_rows(tab, q)
    return page(request, "sellers", "staff/sellers.html",
                {"rows": rows, "tab": tab, "tabs": logic.SELLER_TABS, "counts": counts, "q": q})


@staff_required
def seller_page(request, pk):
    seller = get_object_or_404(SellerProfile.objects.select_related("user"), pk=pk)
    return page(request, "sellers", "staff/seller_detail.html", logic.seller_detail(seller))


@staff_required
def reports(request):
    tab = tab_of(request, logic.REPORT_TABS, "pending")
    context = logic.reports_data(tab)
    context.update({"tab": tab, "tabs": logic.REPORT_TABS})
    return page(request, "reports", "staff/reports.html", context)


@staff_required
def disputes(request):
    tab = tab_of(request, logic.DISPUTE_TABS, "open")
    return page(request, "disputes", "staff/disputes.html",
                {"rows": logic.dispute_rows(tab), "tab": tab, "tabs": logic.DISPUTE_TABS})


@staff_required
def dispute_page(request, pk):
    dispute = get_object_or_404(Dispute.objects.select_related("order__buyer", "order__seller__user"), pk=pk)
    return page(request, "disputes", "staff/dispute_detail.html", logic.dispute_context(dispute))


@staff_required
def restrictions(request):
    return page(request, "restrictions", "staff/restrictions.html",
                {"rows": logic.restriction_rows()})

def admin_required(view):
    @staff_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_superuser:
            flash.error(request, "Only administrators can open that page.")
            return redirect("/staff/")
        return view(request, *args, **kwargs)

    return wrapper


def paginate(request, queryset, per=25):
    page_obj = Paginator(queryset, per).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return {
        "page_obj": page_obj, "query_string": params.urlencode(),
        "page_range": list(page_obj.paginator.get_elided_page_range(
            page_obj.number, on_each_side=1, on_ends=1)),
    }


@admin_required
def users(request):
    tab, q = tab_of(request, logic.USER_TABS, "all"), request.GET.get("q", "").strip()
    queryset, counts = logic.user_queryset(tab, q)
    paging = paginate(request, queryset)
    rows = [{"u": u, "role": logic.role_of(u)} for u in paging["page_obj"]]
    return page(request, "users", "staff/users.html", {
        "rows": rows, "tab": tab, "tabs": logic.USER_TABS, "counts": counts, "q": q, **paging,
    })


@admin_required
def categories(request):
    rows, options = logic.category_tree()
    return page(request, "categories", "staff/categories.html", {"rows": rows, "options": options})


@admin_required
def brands(request):
    return page(request, "brands", "staff/brands.html", {"rows": logic.brand_rows()})


@admin_required
def coupons(request):
    return page(request, "coupons", "staff/coupons.html", {"rows": logic.coupon_rows()})


@admin_required
def promotions(request):
    return page(request, "promotions", "staff/promotions.html", {"rows": logic.promotion_rows()})


@admin_required
def logs(request):
    q = request.GET.get("q", "").strip()
    paging = paginate(request, logic.log_queryset(q), per=50)
    return page(request, "logs", "staff/logs.html", {"q": q, **paging})