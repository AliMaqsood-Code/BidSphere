from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse

from config.api import api_view, error, require_seller, text, to_int
from django.utils import timezone

from bidding import services as bidding_services

from . import services
from .models import Auction, AuctionAnswer, AuctionQuestion, AuctionWatchlist

PUBLIC = ["scheduled", "active", "ended", "sold", "unsold"]
FIELDS = [
    "starting_price", "minimum_increment", "reserve_price", "delivery_fee",
    "extension_window_seconds", "extension_seconds", "max_extensions",
    "start_at", "end_at",
]


def auction_data(auction, user):
    names = [
        "title", "description", "status", "starting_price", "current_price",
        "minimum_increment", "delivery_fee", "start_at", "end_at",
    ]
    data = {name: getattr(auction, name) for name in names}
    data.update(id=auction.pk, product=auction.product.name)
    if user.is_staff or user.pk == auction.seller.user_id:
        data["reserve_price"] = auction.reserve_price
    return data


def visible_auction(user, pk):
    auction = Auction.objects.select_related("seller", "product").get(pk=pk)
    owner = user.is_staff or user.pk == auction.seller.user_id
    if auction.status not in PUBLIC and not owner:
        raise Auction.DoesNotExist
    return auction


def save_auction(auction, data):
    for field in ("title", "description"):
        if field in data:
            setattr(auction, field, text(data[field]))
    for field in FIELDS:
        if field in data:
            value = data[field]
            if value == "":
                value = None
            elif field.endswith("_at") and value is not None:
                value = str(value)
            setattr(auction, field, value)
    if "extension_enabled" in data:
        auction.extension_enabled = data["extension_enabled"] is True
    auction.full_clean()
    auction.save()
    auction.refresh_from_db()
    return auction


@api_view(["GET", "POST"], login=False)
def auction_list(request):
    if request.method == "POST":
        if not request.user.is_authenticated:
            return error("Please log in.", 401)
        seller = require_seller(request.user)
        product = seller.products.get(pk=to_int(request.data.get("product_id")))
        auction = save_auction(
            Auction(seller=seller, product=product), request.data
        )
        return JsonResponse(auction_data(auction, request.user), status=201)

    status = request.GET.get("status", "active")
    if status not in PUBLIC:
        raise ValidationError("Unknown status.")
    auctions = Auction.objects.filter(status=status).select_related("seller", "product")
    query = request.GET.get("q", "").strip()
    if query:
        auctions = auctions.filter(
            Q(title__icontains=query) | Q(product__name__icontains=query)
        )
    if request.GET.get("category"):
        auctions = auctions.filter(
            product__category_id=to_int(request.GET["category"])
        )
    page = Paginator(auctions.order_by("end_at", "id"), 12).get_page(
        request.GET.get("page")
    )
    return JsonResponse({
        "results": [auction_data(a, request.user) for a in page],
        "page": page.number,
        "pages": page.paginator.num_pages,
    })


@api_view(["GET", "PATCH"], login=False)
def auction_detail(request, pk):
    auction = visible_auction(request.user, pk)
    if request.method == "PATCH":
        if require_seller(request.user) != auction.seller:
            raise PermissionDenied("This is not your auction.")
        if auction.status not in ("draft", "rejected"):
            raise ValidationError("Only draft or rejected auctions can be edited.")
        auction = save_auction(auction, request.data)
    data = auction_data(auction, request.user)
    data["questions"] = [
        {
            "id": q.pk,
            "question": q.question_text,
            "answer": q.answer.answer_text if hasattr(q, "answer") else None,
        }
        for q in auction.questions.filter(is_visible=True)
    ]
    return JsonResponse(data)


@api_view(["POST"])
def submit(request, pk):
    auction = require_seller(request.user).auctions.get(pk=pk)
    auction = services.submit_for_approval(auction, request.user)
    return JsonResponse(auction_data(auction, request.user))


@api_view(["POST", "DELETE"])
def watch(request, pk):
    auction = visible_auction(request.user, pk)
    if request.method == "POST":
        AuctionWatchlist.objects.get_or_create(user=request.user, auction=auction)
    else:
        AuctionWatchlist.objects.filter(user=request.user, auction=auction).delete()
    return JsonResponse({"watching": request.method == "POST"})


@api_view(["POST"])
def ask(request, pk):
    auction = visible_auction(request.user, pk)
    if auction.seller.user_id == request.user.pk:
        raise PermissionDenied("You cannot question your own auction.")
    question = AuctionQuestion(
        auction=auction, asked_by=request.user,
        question_text=text(request.data.get("question")),
    )
    question.full_clean()
    question.save()
    return JsonResponse({"id": question.pk}, status=201)


@api_view(["POST"])
def answer(request, pk):
    question = AuctionQuestion.objects.get(pk=pk)
    if question.auction.seller.user_id != request.user.pk:
        raise PermissionDenied("Only the seller can answer.")
    reply = AuctionAnswer(
        question=question, answered_by=request.user,
        answer_text=text(request.data.get("answer")),
    )
    reply.full_clean()
    reply.save()
    return JsonResponse({"id": reply.pk}, status=201)

@api_view(["GET"], login=False)
def live(request, pk):
    auction = visible_auction(request.user, pk)
    user = request.user
    leader = bidding_services.top_bid(auction)
    signed_in = user.is_authenticated
    return JsonResponse({
        "status": auction.status,
        "current_price": auction.current_price,
        "minimum_bid": bidding_services.next_minimum(auction),
        "bid_count": auction.bids.count(),
        "start_at": auction.start_at,
        "end_at": auction.end_at,
        "is_leading": bool(signed_in and leader and leader.bidder_id == user.pk),
        "has_bid": bool(signed_in and auction.bids.filter(bidder=user).exists()),
        "server_time": timezone.now(),
    })

@api_view(["POST"])
def cancel(request, pk):
    auction = require_seller(request.user).auctions.get(pk=pk)
    auction = services.seller_cancel(auction, request.user, text(request.data.get("reason")))
    return JsonResponse(auction_data(auction, request.user))