from communications.services import notify

from .models import SavedSearch, SearchAlert


def matches(search, auction):
    product = auction.product
    text = f"{auction.title} {product.name}".lower()
    price = auction.current_price
    return (
        search.query_text.lower() in text
        and search.category_id in (None, product.category_id)
        and search.product_type in ("", product.product_type)
        and (search.minimum_price is None or price >= search.minimum_price)
        and (search.maximum_price is None or price <= search.maximum_price)
    )


def run_alerts(auction):
    searches = SavedSearch.objects.filter(is_alert_enabled=True).exclude(
        user=auction.seller.user
    )
    for search in searches:
        if not matches(search, auction):
            continue
        alert, created = SearchAlert.objects.get_or_create(
            saved_search=search, auction=auction,
            defaults={"product": auction.product},
        )
        if created:
            alert.notification = notify(
                search.user, "auction", "New match",
                f"{auction.title} matches '{search.name}'.", auction=auction,
            )
            alert.save()