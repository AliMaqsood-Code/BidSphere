from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import JsonResponse

from accounts.models import SellerProfile
from auctions.models import AuctionReport
from auctions.views import visible_auction
from config.api import api_view, text, to_int
from orders.views import party_order

from . import services
from .models import Dispute


def reason_from(data):
    reason = text(data.get("reason"))
    if not reason or len(reason) > 50:
        raise ValidationError("Give a reason of up to 50 characters.")
    return reason


def own_disputes(user):
    if user.is_staff:
        return Dispute.objects.all()
    return Dispute.objects.filter(
        Q(order__buyer=user) | Q(order__seller__user=user)
    )


@api_view(["GET", "POST"])
def disputes(request):
    if request.method == "POST":
        order = party_order(request.user, to_int(request.data.get("order_id")))
        description = text(request.data.get("description"))
        if not description:
            raise ValidationError("Describe the problem.")
        dispute = services.open_dispute(
            order, request.user, reason_from(request.data), description
        )
        return JsonResponse({"id": dispute.pk}, status=201)
    results = own_disputes(request.user).values("id", "order_id", "reason", "status")
    return JsonResponse({"results": list(results)})


@api_view(["GET", "POST"])
def dispute_detail(request, pk):
    dispute = own_disputes(request.user).get(pk=pk)
    if request.method == "POST":
        services.add_dispute_message(
            dispute, request.user, text(request.data.get("message"))
        )
    return JsonResponse({
        "status": dispute.status,
        "description": dispute.description,
        "resolution": dispute.resolution,
        "messages": [
            {"sender": m.sender.username, "message": m.message_text}
            for m in dispute.messages.select_related("sender").order_by("id")
        ],
    })


@api_view(["POST"])
def resolve(request, pk):
    services.require_admin(request.user)
    resolution = text(request.data.get("resolution"))
    if not resolution:
        raise ValidationError("Enter a resolution.")
    dispute = services.resolve_dispute(
        Dispute.objects.get(pk=pk), request.user, resolution,
        rejected=request.data.get("rejected") is True,
    )
    return JsonResponse({"status": dispute.status})


@api_view(["POST"])
def report_user(request):
    data = request.data
    if data.get("order_id"):
        order = party_order(request.user, to_int(data["order_id"]))
        is_buyer = order.buyer_id == request.user.pk
        reported = order.seller.user if is_buyer else order.buyer
    else:
        reported = SellerProfile.objects.get(pk=to_int(data.get("seller_id"))).user
    services.report_user(
        request.user, reported, reason_from(data), text(data.get("details"))
    )
    return JsonResponse({"ok": True}, status=201)


@api_view(["POST"])
def report_auction(request):
    auction = visible_auction(request.user, to_int(request.data.get("auction_id")))
    report = AuctionReport(
        auction=auction, reported_by=request.user,
        reason=reason_from(request.data),
        details=text(request.data.get("details")),
    )
    report.full_clean()
    report.save()
    return JsonResponse({"ok": True}, status=201)