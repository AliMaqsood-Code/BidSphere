from django.db import transaction
from django.db.models import Avg
from django.http import JsonResponse

from accounts.models import SellerProfile
from auctions.views import visible_auction
from config.api import api_view, error, text, to_int
from orders.models import Order
from orders.views import party_order

from . import services
from .models import Conversation, NotificationPreference, Review

PREFERENCES = [
    "auction_updates", "bid_updates", "order_updates",
    "message_updates", "promotion_updates",
]


@api_view(["GET", "POST"])
@transaction.atomic
def conversations(request):
    user = request.user
    if request.method == "GET":
        results = user.conversations.values("id", "subject", "updated_at")
        return JsonResponse({"results": list(results)})

    auction = order = None
    if request.data.get("order_id"):
        order = party_order(user, to_int(request.data["order_id"]))
        buyer, seller = order.buyer, order.seller.user
        if user not in (buyer, seller):
            return error("Not allowed.", 403)
        other = seller if user == buyer else buyer
        subject = order.order_number
    else:
        auction = visible_auction(user, to_int(request.data.get("auction_id")))
        other = auction.seller.user
        if other == user:
            return error("You cannot message yourself.", 400)
        subject = auction.title

    conversation = (
        Conversation.objects.filter(auction=auction, order=order, participants=user)
        .filter(participants=other)
        .first()
    )
    if conversation is None:
        conversation = Conversation.objects.create(
            subject=subject, auction=auction, order=order
        )
        conversation.participants.add(user, other)
    services.send_message(conversation, user, text(request.data.get("message")))
    return JsonResponse({"id": conversation.pk}, status=201)


@api_view(["GET", "POST"])
def conversation_detail(request, pk):
    conversation = request.user.conversations.get(pk=pk)
    if request.method == "POST":
        message = services.send_message(
            conversation, request.user, text(request.data.get("message"))
        )
        return JsonResponse({"id": message.pk}, status=201)
    messages = services.read_messages(conversation, request.user)
    return JsonResponse({"results": [
        {
            "sender": m.sender.username,
            "message": m.message_text,
            "created_at": m.created_at,
        }
        for m in messages.select_related("sender")
    ]})


@api_view(["GET"])
def notifications(request):
    items = request.user.notifications.all()
    fields = ("id", "title", "message", "is_read", "created_at")
    return JsonResponse({
        "unread": items.filter(is_read=False).count(),
        "results": list(items.values(*fields)[:50]),
    })


@api_view(["POST"])
def read_all(request):
    request.user.notifications.update(is_read=True)
    return JsonResponse({"ok": True})


@api_view(["GET", "PATCH"])
def preferences(request):
    preference, _ = NotificationPreference.objects.get_or_create(user=request.user)
    if request.method == "PATCH":
        for name in PREFERENCES:
            if name in request.data:
                setattr(preference, name, request.data[name] is True)
        preference.save()
    return JsonResponse({name: getattr(preference, name) for name in PREFERENCES})


@api_view(["POST"])
def reviews(request):
    order = Order.objects.get(
        pk=to_int(request.data.get("order_id")), buyer=request.user
    )
    review = services.create_review(
        order, request.user, request.data.get("rating"),
        text(request.data.get("comment")),
    )
    return JsonResponse({"id": review.pk}, status=201)


@api_view(["POST"])
def review_response(request, pk):
    review = Review.objects.get(pk=pk)
    services.respond_to_review(review, request.user, text(request.data.get("response")))
    return JsonResponse({"ok": True}, status=201)


@api_view(["GET"], login=False)
def seller_page(request, pk):
    seller = SellerProfile.objects.get(
        pk=pk, verification_status="approved", is_suspended=False
    )
    items = seller.reviews.all()
    return JsonResponse({
        "store_name": seller.store_name,
        "store_description": seller.store_description,
        "rating": items.aggregate(value=Avg("rating"))["value"],
        "reviews": [
            {
                "rating": r.rating,
                "comment": r.comment,
                "response": r.response.response_text if hasattr(r, "response") else None,
            }
            for r in items
        ],
        "auctions": list(
            seller.auctions.filter(status="active").values("id", "title")
        ),
    })