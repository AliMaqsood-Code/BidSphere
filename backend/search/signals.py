from django.db.models.signals import post_save
from django.dispatch import receiver

from auctions.models import AuctionStatusHistory

from .services import run_alerts


@receiver(post_save, sender=AuctionStatusHistory)
def alert_on_activation(sender, instance, created, **kwargs):
    if created and instance.new_status == "active":
        run_alerts(instance.auction)