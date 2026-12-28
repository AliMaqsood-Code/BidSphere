from django.db import transaction
from django.utils import timezone

from auctions.models import Auction
from auctions.services import change_status
from bidding.services import is_restricted

from .models import DeliveryAddressSnapshot, Invoice, Order, OrderItem

ADDRESS_FIELDS = [
    "recipient_name", "phone_number", "address_line_1", "address_line_2",
    "city", "state_or_region", "postal_code", "country",
]


def create_order(auction, price):
    product = auction.product
    order = Order.objects.create(
        buyer=auction.winner, seller=auction.seller, auction=auction,
        subtotal=price, delivery_fee=auction.delivery_fee,
    )
    OrderItem.objects.create(
        order=order, product=product, product_name=product.name,
        product_type=product.product_type, unit_price=price, line_total=price,
    )
    Invoice.objects.create(
        order=order, subtotal=order.subtotal, delivery_fee=order.delivery_fee,
        discount_amount=order.discount_amount, total_amount=order.total_amount,
    )
    if product.product_type == "physical":
        address = order.buyer.addresses.filter(is_default=True).first()
        if address:
            DeliveryAddressSnapshot.objects.create(
                order=order,
                **{field: getattr(address, field) for field in ADDRESS_FIELDS},
            )
    return order


@transaction.atomic
def close_auction(auction_id):
    auction = Auction.objects.select_for_update().get(pk=auction_id)
    if auction.status != "active" or auction.end_at > timezone.now():
        return None

    auction = change_status(auction, "ended", reason="End time reached")
    winning = next(
        (
            bid for bid in auction.bids.order_by("-amount", "id")
            if bid.bidder.is_active and not is_restricted(auction, bid.bidder)
        ),
        None,
    )
    reserve = auction.reserve_price
    if winning is None or (reserve is not None and winning.amount < reserve):
        return change_status(auction, "unsold", reason="No bid met the requirements")

    auction = change_status(auction, "sold", winner=winning.bidder)
    create_order(auction, winning.amount)
    return auction