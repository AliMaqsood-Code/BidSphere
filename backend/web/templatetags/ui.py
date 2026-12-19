from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()

STATUS = {
    "draft": ("Draft", "pencil"),
    "pending": ("Pending approval", "hourglass-split"),
    "rejected": ("Rejected", "x-circle"),
    "scheduled": ("Upcoming", "calendar-event"),
    "active": ("Live", "broadcast"),
    "ended": ("Closed", "lock"),
    "sold": ("Sold", "check-circle"),
    "unsold": ("Unsold", "dash-circle"),
    "cancelled": ("Cancelled", "slash-circle"),
}

ICONS = {
    "electronics": "cpu", "phones": "phone", "laptops": "laptop",
    "cameras": "camera", "watches": "smartwatch", "furniture": "house-door",
    "collectibles": "gem", "clothing": "bag", "digital goods": "cloud-arrow-down",
    "ebooks": "book", "software": "terminal", "design templates": "palette",
}


@register.filter
def category_icon(name):
    return ICONS.get(str(name).lower(), "grid")

@register.filter
def pkr(value):
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return ""
    text = f"{amount:,.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    return f"Rs. {text}"


@register.filter
def status_label(status):
    return STATUS.get(status, (str(status).title(), "circle"))[0]


@register.filter
def status_icon(status):
    return STATUS.get(status, (str(status).title(), "circle"))[1]


@register.filter
def startswith(value, prefix):
    return str(value).startswith(prefix)