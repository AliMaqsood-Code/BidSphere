from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone

from auctions.models import Auction
from communications.models import Message
from config.api import api_view
from orders.models import Order

from . import staff
from .buyer import person_label
from .queries import PUBLIC


def int_list(raw, limit=50):
    found = []
    for part in str(raw or "").split(","):
        part = part.strip()
        if part.isdigit() and int(part) > 0 and int(part) not in found:
            found.append(int(part))
    return found[:limit]


def one_int(raw):
    return int(raw) if str(raw or "").isdigit() else None


def notification_link(user, note):
    if note.related_order_id and note.related_order.buyer_id == user.pk:
        return f"/buyer/orders/{note.related_order_id}/"
    if note.related_order_id and note.related_order.seller.user_id == user.pk:
        return f"/seller/orders/{note.related_order_id}/"
    if note.related_auction_id:
        return f"/auctions/{note.related_auction_id}/"
    return ""


def auction_numbers(ids):
    rows = Auction.objects.filter(pk__in=ids, status__in=PUBLIC).annotate(
        bid_count=Count("bids")
    )
    return {
        str(a.pk): {"status": a.status, "price": a.current_price,
                    "bids": a.bid_count, "end_at": a.end_at}
        for a in rows
    }


@api_view(["GET"], login=False)
def live(request):
    user, params = request.user, request.GET
    data = {
        "server_time": timezone.now(),
        "auctions": auction_numbers(int_list(params.get("auctions"))),
    }
    if not user.is_authenticated:
        return JsonResponse(data)

    notes = user.notifications
    data["unread_notifications"] = notes.filter(is_read=False).count()
    data["unread_messages"] = Message.objects.filter(
        conversation__participants=user, is_read=False
    ).exclude(sender=user).count()
    data["latest_id"] = notes.order_by("-id").values_list("id", flat=True).first() or 0
    data["new"] = []
    since = one_int(params.get("since"))
    if since is not None:
        fresh = (
            notes.filter(id__gt=since)
            .select_related("related_order__seller", "related_auction").order_by("id")[:5]
        )
        data["new"] = [
            {"id": n.pk, "title": n.title, "message": n.message,
             "link": notification_link(user, n)}
            for n in fresh
        ]
    if user.is_staff:
        data["staff"] = staff.queue_counts()

    thread = one_int(params.get("thread"))
    conversation = user.conversations.filter(pk=thread).first() if thread else None
    if conversation:
        items = list(
            conversation.messages.filter(id__gt=one_int(params.get("after")) or 0)
            .select_related("sender").order_by("id")
        )
        Message.objects.filter(
            pk__in=[m.pk for m in items if m.sender_id != user.pk and not m.is_read]
        ).update(is_read=True, read_at=timezone.now())
        data["messages"] = [
            {"id": m.pk, "mine": m.sender_id == user.pk,
             "who": "You" if m.sender_id == user.pk else person_label(m.sender),
             "text": m.message_text, "at": m.created_at}
            for m in items
        ]

    order_id = one_int(params.get("order"))
    if order_id:
        status = (
            Order.objects.filter(Q(buyer=user) | Q(seller__user=user), pk=order_id)
            .values_list("status", flat=True).first()
        )
        if status:
            data["order"] = {"id": order_id, "status": status}
    return JsonResponse(data)