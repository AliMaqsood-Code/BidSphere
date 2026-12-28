from django.db.models import Count

from auctions.models import Auction


def card_queryset():
    return (
        Auction.objects.select_related("product__category", "seller")
        .prefetch_related("product__images")
        .annotate(bid_count=Count("bids", distinct=True))
    )


def watching_ids(user):
    if not user.is_authenticated:
        return set()
    return set(user.watchlist.values_list("auction_id", flat=True))


def card_data(auction, watching=frozenset()):
    product = auction.product
    images = list(product.images.all())
    image = next((i for i in images if i.is_primary), images[0] if images else None)
    return {
        "id": auction.pk,
        "url": f"/auctions/{auction.pk}/",
        "title": auction.title,
        "image": image.image.url if image else "",
        "alt": (image.alt_text if image and image.alt_text else auction.title),
        "category": product.category.name,
        "type": product.product_type,
        "price": auction.current_price,
        "bid_count": auction.bid_count,
        "start_at": auction.start_at,
        "end_at": auction.end_at,
        "status": auction.status,
        "watching": auction.pk in watching,
        "seller": auction.seller.store_name,
    }