from django.http import JsonResponse

from auctions.views import visible_auction
from config.api import api_view, error, parse_amount

from . import services


def position(auction, user):
    auction.refresh_from_db()
    leader = services.top_bid(auction)
    return JsonResponse(
        {
            "current_price": auction.current_price,
            "is_leading": bool(leader and leader.bidder_id == user.pk),
            "end_at": auction.end_at,
        },
        status=201,
    )


@api_view(["GET", "POST"], login=False)
def bids(request, pk):
    auction = visible_auction(request.user, pk)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return error("Please log in.", 401)
        amount = parse_amount(request.data.get("amount"))
        services.place_bid(auction, request.user, amount)
        return position(auction, request.user)
    history = auction.bids.select_related("bidder")[:50]
    return JsonResponse({"results": [
        {
            "bidder": f"{bid.bidder.username[:1]}***",
            "mine": request.user.is_authenticated and bid.bidder_id == request.user.pk,
            "amount": bid.amount,
            "automatic": bid.is_automatic,
            "created_at": bid.created_at,
        }
        for bid in history
    ]})


@api_view(["POST"])
def auto_bid(request, pk):
    auction = visible_auction(request.user, pk)
    maximum = parse_amount(request.data.get("maximum"))
    services.set_auto_bid(auction, request.user, maximum)
    return position(auction, request.user)