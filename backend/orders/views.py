import os

from django.db.models import Q
from django.http import FileResponse, Http404, JsonResponse
from django.urls import reverse

from config.api import api_view, error, text, to_int
from promotions.services import apply_coupon

from . import payments
from .models import DigitalDeliveryAccess, Order


def order_data(order):
    payment = order.payments.exclude(status="cancelled").first()
    address = getattr(order, "address", None)
    shipment = getattr(order, "shipment", None)
    return {
        "id": order.pk,
        "order_number": order.order_number,
        "status": order.status,
        "seller": order.seller.store_name,
        "subtotal": order.subtotal,
        "delivery_fee": order.delivery_fee,
        "discount_amount": order.discount_amount,
        "total_amount": order.total_amount,
        "invoice_number": order.invoice.invoice_number,
        "items": [
            {"name": item.product_name, "type": item.product_type}
            for item in order.items.all()
        ],
        "payment": payment and {"method": payment.method, "status": payment.status},
        "address": address and {
            "recipient_name": address.recipient_name,
            "address_line_1": address.address_line_1,
            "city": address.city,
        },
        "shipment": shipment and {
            "status": shipment.status,
            "carrier": shipment.carrier_name,
            "tracking": shipment.tracking_number,
        },
    }


def party_order(user, pk):
    orders = Order.objects.all()
    if not user.is_staff:
        orders = orders.filter(Q(buyer=user) | Q(seller__user=user))
    return orders.get(pk=pk)


ACTIONS = {
    "address": lambda order, user, data: payments.set_delivery_address(
        order, user, user.addresses.get(pk=to_int(data.get("address_id")))
    ),
    "coupon": lambda order, user, data: apply_coupon(
        order, user, text(data.get("code"))
    ),
    "payment-method": lambda order, user, data: payments.choose_payment_method(
        order, user, text(data.get("method"))
    ),
    "confirm": lambda order, user, data: payments.confirm_order(order, user),
    "ship": lambda order, user, data: payments.ship_order(
        order, user, text(data.get("carrier")), text(data.get("tracking"))
    ),
    "delivered": lambda order, user, data: payments.mark_delivered(order, user),
    "cash": lambda order, user, data: payments.record_cash(
        order, user, text(data.get("note"))
    ),
    "tracking": lambda order, user, data: payments.add_tracking(
        order, user, text(data.get("status")), text(data.get("location")),
        text(data.get("description"))
    ),
}


@api_view(["GET"])
def order_list(request):
    if request.GET.get("role") == "seller":
        orders = Order.objects.filter(seller__user=request.user)
    else:
        orders = Order.objects.filter(buyer=request.user)
    return JsonResponse({"results": [order_data(o) for o in orders]})


@api_view(["GET"])
def order_detail(request, pk):
    return JsonResponse(order_data(party_order(request.user, pk)))


@api_view(["POST"])
def order_action(request, pk, name):
    if name not in ACTIONS:
        return error("Not found.", 404)
    order = party_order(request.user, pk)
    ACTIONS[name](order, request.user, request.data)
    return JsonResponse(order_data(party_order(request.user, pk)))


@api_view(["GET"])
def downloads(request):
    accesses = DigitalDeliveryAccess.objects.filter(
        buyer=request.user, is_active=True
    ).select_related("order_item")
    return JsonResponse({"results": [
        {
            "name": access.order_item.product_name,
            "url": reverse("download", args=[access.access_token]),
        }
        for access in accesses
    ]})


@api_view(["GET"])
def download(request, token):
    file = payments.download_file(token, request.user)
    try:
        handle = file.open("rb")
    except FileNotFoundError:
        raise Http404("File is missing.")
    return FileResponse(
        handle, as_attachment=True, filename=os.path.basename(file.name)
    )