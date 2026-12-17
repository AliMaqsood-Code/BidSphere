import os
from functools import wraps

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.http import FileResponse, Http404, JsonResponse
from django.utils import timezone

from accounts.models import SellerProfile, SellerVerificationDocument, User
from auctions import services as auction_services
from auctions.models import Auction, AuctionReport
from bidding.models import BidderRestriction
from catalog.models import Brand, Category
from communications.services import notify
from config.api import api_view, error, text, to_int
from promotions.models import Coupon, Promotion

from .models import AdminActionLog, UserReport
from .services import log_action


def role_view(methods, superuser=False):
    def decorator(view):
        @api_view(methods)
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if superuser and not request.user.is_superuser:
                raise PermissionDenied("Administrators only.")
            if not request.user.is_staff:
                raise PermissionDenied("Moderators only.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


# ---------- auctions ----------

@role_view(["GET"])
def auction_queue(request):
    status = request.GET.get("status", "pending")
    if status not in Auction.Status.values:
        raise ValidationError("Unknown status.")
    rows = Auction.objects.filter(status=status).values(
        "id", "title", "status", "seller__store_name", "end_at"
    )
    return JsonResponse({"results": list(rows)})


@role_view(["POST"])
def auction_action(request, pk, name):
    auction = Auction.objects.get(pk=pk)
    reason = text(request.data.get("reason"))
    if name == "approve":
        result = auction_services.approve(auction, request.user)
    elif name == "reject":
        result = auction_services.reject(auction, request.user, reason)
    elif name == "cancel":
        result = auction_services.change_status(
            auction, "cancelled", request.user, reason
        )
    else:
        return error("Not found.", 404)
    log_action(request.user, f"auction_{name}", result, reason)
    return JsonResponse({"status": result.status})


# ---------- sellers and documents ----------

SELLER_ACTIONS = {
    "approve": {"verification_status": "approved"},
    "reject": {"verification_status": "rejected"},
    "suspend": {"is_suspended": True},
    "unsuspend": {"is_suspended": False},
}


@role_view(["GET"])
def seller_list(request):
    rows = SellerProfile.objects.all()
    if request.GET.get("status"):
        rows = rows.filter(verification_status=request.GET["status"])
    fields = ("id", "store_name", "verification_status", "is_suspended")
    return JsonResponse({"results": list(rows.values(*fields))})


@role_view(["POST"])
def seller_action(request, pk, name):
    if name not in SELLER_ACTIONS:
        return error("Not found.", 404)
    seller = SellerProfile.objects.get(pk=pk)
    for field, value in SELLER_ACTIONS[name].items():
        setattr(seller, field, value)
    if name == "approve":
        seller.verified_at = timezone.now()
    seller.save()
    log_action(request.user, f"seller_{name}", seller, "")
    notify(seller.user, "auction", "Seller account", f"Your store was {name}d.")
    return JsonResponse({"ok": True})


@role_view(["GET"])
def seller_documents(request, pk):
    rows = SellerVerificationDocument.objects.filter(seller_id=pk)
    fields = ("id", "document_type", "status", "admin_note")
    return JsonResponse({"results": list(rows.values(*fields))})


@role_view(["GET"])
def document_file(request, pk):
    document = SellerVerificationDocument.objects.get(pk=pk)
    try:
        handle = document.document_file.open("rb")
    except FileNotFoundError:
        raise Http404("File is missing.")
    name = os.path.basename(document.document_file.name)
    return FileResponse(handle, as_attachment=True, filename=name)


@role_view(["POST"])
def document_action(request, pk, name):
    states = {"approve": "approved", "reject": "rejected"}
    if name not in states:
        return error("Not found.", 404)
    document = SellerVerificationDocument.objects.get(pk=pk)
    document.status = states[name]
    document.admin_note = text(request.data.get("note"))
    document.reviewed_by = request.user
    document.reviewed_at = timezone.now()
    document.save()
    log_action(request.user, f"document_{name}", document, document.admin_note)
    return JsonResponse({"status": document.status})


# ---------- reports and restrictions ----------

REPORTS = {"users": UserReport, "auctions": AuctionReport}
REPORT_STATES = {"review": "reviewed", "dismiss": "dismissed", "action": "action_taken"}


@role_view(["GET"])
def report_list(request):
    status = request.GET.get("status", "pending")
    users = UserReport.objects.filter(status=status).values(
        "id", "reason", "details", "reported_user__username"
    )
    auctions = AuctionReport.objects.filter(status=status).values(
        "id", "reason", "details", "auction__title"
    )
    return JsonResponse({"users": list(users), "auctions": list(auctions)})


@role_view(["POST"])
def report_action(request, kind, pk, name):
    if kind not in REPORTS or name not in REPORT_STATES:
        return error("Not found.", 404)
    report = REPORTS[kind].objects.get(pk=pk)
    report.status = REPORT_STATES[name]
    report.reviewed_by = request.user
    report.reviewed_at = timezone.now()
    report.save()
    log_action(request.user, f"report_{name}", report, "")
    return JsonResponse({"status": report.status})


@role_view(["GET", "POST"])
def restrictions(request):
    if request.method == "GET":
        rows = BidderRestriction.objects.filter(is_active=True).values(
            "id", "user__username", "auction_id", "reason", "ends_at"
        )
        return JsonResponse({"results": list(rows)})
    data = request.data
    target = User.objects.get(pk=to_int(data.get("user_id")))
    if target.is_staff:
        raise ValidationError("Staff accounts cannot be restricted.")
    auction_id = data.get("auction_id")
    restriction = BidderRestriction(
        user=target, restricted_by=request.user,
        auction=Auction.objects.get(pk=to_int(auction_id)) if auction_id else None,
        reason=text(data.get("reason")),
        ends_at=text(data.get("ends_at")) or None,
    )
    restriction.full_clean()
    restriction.save()
    log_action(request.user, "restrict_bidder", restriction, restriction.reason)
    return JsonResponse({"id": restriction.pk}, status=201)


@role_view(["POST"])
def lift_restriction(request, pk):
    restriction = BidderRestriction.objects.get(pk=pk)
    restriction.is_active = False
    restriction.save()
    log_action(request.user, "lift_restriction", restriction, "")
    return JsonResponse({"ok": True})


# ---------- administrators only ----------

USER_ACTIONS = {
    "deactivate": {"is_active": False},
    "activate": {"is_active": True},
    "make-moderator": {"is_staff": True},
    "remove-moderator": {"is_staff": False},
}


@role_view(["GET"], superuser=True)
def user_list(request):
    users = User.objects.order_by("id")
    query = request.GET.get("q", "").strip()
    if query:
        users = users.filter(email__icontains=query) | users.filter(
            username__icontains=query
        )
    page = Paginator(users.distinct().order_by("id"), 25).get_page(
        request.GET.get("page")
    )
    fields = ("id", "email", "username", "is_active", "is_staff", "is_superuser")
    return JsonResponse({
        "results": list(page.object_list.values(*fields)),
        "page": page.number,
        "pages": page.paginator.num_pages,
    })


@role_view(["POST"], superuser=True)
def user_action(request, pk, name):
    if name not in USER_ACTIONS:
        return error("Not found.", 404)
    target = User.objects.get(pk=pk)
    if target.is_superuser or target.pk == request.user.pk:
        raise ValidationError("This account cannot be changed here.")
    for field, value in USER_ACTIONS[name].items():
        setattr(target, field, value)
    target.save()
    log_action(request.user, f"user_{name}", target, "")
    return JsonResponse({"ok": True})


@role_view(["GET"], superuser=True)
def activity_log(request):
    rows = AdminActionLog.objects.order_by("-id").values(
        "admin_user__username", "action_type", "target_model", "description", "created_at"
    )[:100]
    return JsonResponse({"results": list(rows)})


def crud(model, fields, listing, extra=None):
    def save(obj, request):
        for field in fields:
            if field not in request.data:
                continue
            value = request.data[field]
            if value == "" and obj._meta.get_field(field).null:
                value = None
            elif field == "code":
                value = text(value).upper()
            elif field.endswith("_at") and value is not None:
                value = str(value)
            setattr(obj, field, value)
        adding = obj.pk is None
        try:
            obj.full_clean()
            obj.save()
        except TypeError:
            raise ValidationError("A value has the wrong type.")
        except IntegrityError:
            raise ValidationError("This conflicts with an existing record.")
        action = "create" if adding else "update"
        log_action(request.user, f"{action}_{model.__name__.lower()}", obj, "")
        return obj

    @role_view(["GET", "POST"], superuser=True)
    def collection(request):
        if request.method == "POST":
            obj = save(model(**(extra(request) if extra else {})), request)
            return JsonResponse({"id": obj.pk}, status=201)
        rows = model.objects.order_by("id").values("id", *listing)
        return JsonResponse({"results": list(rows)})

    @role_view(["PATCH"], superuser=True)
    def item(request, pk):
        obj = save(model.objects.get(pk=pk), request)
        return JsonResponse({"id": obj.pk})

    return collection, item


category_list, category_item = crud(
    Category, ["name", "description", "parent_id", "is_active"],
    ["name", "parent_id", "is_active"],
)
brand_list, brand_item = crud(
    Brand, ["name", "description", "is_active"], ["name", "is_active"]
)
coupon_list, coupon_item = crud(
    Coupon,
    ["code", "discount_type", "discount_value", "minimum_order_amount",
     "maximum_discount", "usage_limit", "per_user_limit", "starts_at",
     "ends_at", "is_active"],
    ["code", "discount_type", "discount_value", "ends_at", "is_active"],
)
promotion_list, promotion_item = crud(
    Promotion, ["title", "description", "starts_at", "ends_at", "is_active"],
    ["title", "starts_at", "ends_at", "is_active"],
    extra=lambda request: {"created_by": request.user},
)