from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.utils import timezone

from auctions.models import Auction
from auctions.services import change_status
from orders.services import close_auction


class Command(BaseCommand):
    help = "Close expired auctions and activate scheduled ones."

    def handle(self, *args, **options):
        now = timezone.now()

        expired = Auction.objects.filter(status="active", end_at__lte=now)
        for auction in expired:
            try:
                result = close_auction(auction.pk)
                if result:
                    self.stdout.write(f"{result}: {result.status}")
            except ValidationError as error:
                self.stderr.write(f"{auction}: {' '.join(error.messages)}")

        due = Auction.objects.filter(status="scheduled", start_at__lte=now)
        for auction in due:
            try:
                change_status(auction, "active", reason="Start time reached")
                self.stdout.write(f"{auction}: active")
            except ValidationError as error:
                self.stderr.write(f"{auction}: {' '.join(error.messages)}")