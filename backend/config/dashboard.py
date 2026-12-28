from django.db.models import Avg, Count, Sum
from django.http import JsonResponse

from accounts.models import SellerProfile, User
from auctions.models import Auction, AuctionReport
from bidding.models import Bid
from moderation.models import AdminActionLog, Dispute, UserReport
from moderation.services import require_admin
from orders.models import Order

from .api import api_view, require_seller


def by_status(auctions):
    rows = auctions.values("status").annotate(count=Count("id")).order_by("status")
    return {row["status"]: row["count"] for row in rows}


def sales(orders):
    completed = orders.filter(status="completed")
    return completed.aggregate(value=Sum("total_amount"))["value"] or 0


@api_view(["GET"])
def buyer(request):
    user = request.user
    fields = ("id", "title", "status", "current_price", "end_at")
    return JsonResponse({
        "watchlist": list(
            Auction.objects.filter(watchers__user=user).values(*fields)
        ),
        "bidding": list(
            Auction.objects.filter(status="active", bids__bidder=user)
            .distinct().values(*fields)
        ),
        "won": Auction.objects.filter(winner=user).count(),
        "orders": user.orders.count(),
    })


@api_view(["GET"])
def seller(request):
    profile = require_seller(request.user)
    return JsonResponse({
        "products": profile.products.count(),
        "auctions": by_status(profile.auctions.all()),
        "bids": Bid.objects.filter(auction__seller=profile).count(),
        "sales": sales(profile.orders.all()),
        "rating": profile.reviews.aggregate(value=Avg("rating"))["value"],
    })


@api_view(["GET"])
def admin_stats(request):
    require_admin(request.user)
    logs = AdminActionLog.objects.order_by("-id")
    return JsonResponse({
        "users": User.objects.count(),
        "auctions": by_status(Auction.objects.all()),
        "pending_sellers": SellerProfile.objects.filter(
            verification_status="pending"
        ).count(),
        "open_disputes": Dispute.objects.filter(
            status__in=["open", "under_review"]
        ).count(),
        "pending_reports": (
            UserReport.objects.filter(status="pending").count()
            + AuctionReport.objects.filter(status="pending").count()
        ),
        "sales": sales(Order.objects.all()),
        "recent_actions": list(
            logs.values("action_type", "description", "created_at")[:10]
        ),
    })