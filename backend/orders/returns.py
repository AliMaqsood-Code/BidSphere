from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from config.api import api_view, error, text

from .models import ReturnRequest
from .views import party_order


@api_view(["POST"])
@transaction.atomic
def request_return(request, pk):
    order = party_order(request.user, pk)
    if order.buyer_id != request.user.pk:
        raise PermissionDenied("Only the buyer can request a return.")
    if order.status != "completed" or order.items.filter(product_type="digital"):
        raise ValidationError("Only completed physical orders can be returned.")
    if order.returns.exclude(status="rejected").exists():
        raise ValidationError("A return already exists for this order.")
    item = ReturnRequest(
        order=order, requested_by=request.user,
        reason=text(request.data.get("reason")),
        description=text(request.data.get("description")),
    )
    item.full_clean()
    item.save()
    return JsonResponse({"id": item.pk}, status=201)


@api_view(["POST"])
@transaction.atomic
def review_return(request, pk, name):
    changes = {
        "approve": ("pending", "approved"),
        "reject": ("pending", "rejected"),
        "complete": ("approved", "completed"),
    }
    if name not in changes:
        return error("Not found.", 404)
    item = ReturnRequest.objects.select_for_update().get(pk=pk)
    if not (request.user.is_staff or item.order.seller.user_id == request.user.pk):
        raise PermissionDenied("Only the seller or an administrator can do this.")
    old, new = changes[name]
    if item.status != old:
        raise ValidationError(f"The return must be {old}.")
    item.status = new
    item.reviewed_by = request.user
    item.reviewed_at = timezone.now()
    item.save()
    return JsonResponse({"status": item.status})