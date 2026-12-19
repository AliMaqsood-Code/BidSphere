from datetime import timedelta

from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme


def safe_next(request):
    target = request.GET.get("next", "")
    allowed = url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return target if allowed and target.startswith("/") else "/"


def home(request):
    return render(request, "marketplace/home.html")


def login_page(request):
    target = safe_next(request)
    if request.user.is_authenticated:
        return redirect(target)
    return render(request, "accounts/login.html", {"next_url": target})


def register_page(request):
    target = safe_next(request)
    if request.user.is_authenticated:
        return redirect(target)
    return render(request, "accounts/register.html", {"next_url": target})


def styleguide(request):
    now = timezone.now()

    def sample(number, title, status, price, bids, hours, kind="physical", category="Phones"):
        return {
            "id": 900000 + number, "url": "#", "title": title, "image": "",
            "alt": title, "category": category, "type": kind, "price": price,
            "bid_count": bids, "end_at": now + timedelta(hours=hours),
            "start_at": now + timedelta(hours=hours - 48), "status": status,
            "watching": number == 2, "seller": "TechHub Lahore", "demo": True,
        }

    cards = [
        sample(1, "iPhone 13 128GB, PTA approved", "active", 73000, 9, 50),
        sample(2, "Seiko 5 Automatic", "active", 16500, 3, 0.4, category="Watches"),
        sample(3, "Canon EOS 200D II", "scheduled", 30000, 0, 20, category="Cameras"),
        sample(4, "Python for Beginners (Ebook)", "sold", 600, 3, -5, "digital", "Ebooks"),
    ]
    statuses = [
        "draft", "pending", "rejected", "scheduled", "active",
        "ended", "sold", "unsold", "cancelled",
    ]
    tokens = ["bg", "surface", "card", "line", "text", "muted", "primary", "success", "danger", "navy"]
    return render(request, "marketplace/styleguide.html", {
        "cards": cards, "statuses": statuses, "tokens": tokens,
    })