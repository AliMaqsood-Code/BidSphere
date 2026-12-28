from accounts.models import SellerProfile
from catalog.models import Category


def site(request):
    context = {
        "nav_categories": list(
            Category.objects.filter(parent__isnull=True, is_active=True).order_by("name")[:8]
        ),
        "has_store": False,
        "unread_count": 0,
    }
    user = request.user
    if user.is_authenticated:
        context["has_store"] = SellerProfile.objects.filter(user=user).exists()
        context["unread_count"] = user.notifications.filter(is_read=False).count()
    return context