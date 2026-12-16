from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from auctions.models import Auction

User = settings.AUTH_USER_MODEL


class Bid(models.Model):
    auction = models.ForeignKey(Auction, on_delete=models.PROTECT, related_name="bids")
    bidder = models.ForeignKey(User, on_delete=models.PROTECT, related_name="bids")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_automatic = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-amount", "id"]
        indexes = [
            models.Index(fields=["auction", "-amount"]),
            models.Index(fields=["auction", "-created_at"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Bids cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Bids cannot be deleted.")

    def __str__(self):
        return f"{self.bidder} bid {self.amount} on {self.auction}"


class AutoBid(models.Model):
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="auto_bids")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="auto_bids")
    maximum_amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["auction", "user"], name="unique_auto_bid")
        ]

    def __str__(self):
        return f"{self.user} up to {self.maximum_amount}"


class AutoBidExecution(models.Model):
    class Status(models.TextChoices):
        EXECUTED = "executed", "Executed"
        SKIPPED = "skipped", "Skipped"
        LIMIT_REACHED = "limit_reached", "Limit Reached"
        FAILED = "failed", "Failed"

    auto_bid = models.ForeignKey(AutoBid, on_delete=models.CASCADE, related_name="executions")
    triggering_bid = models.ForeignKey(
        Bid, on_delete=models.SET_NULL, null=True, blank=True, related_name="triggered"
    )
    generated_bid = models.OneToOneField(
        Bid, on_delete=models.SET_NULL, null=True, blank=True, related_name="execution"
    )
    attempted_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.auto_bid}: {self.status}"


class BidderRestriction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bid_restrictions")
    auction = models.ForeignKey(
        Auction, on_delete=models.CASCADE, null=True, blank=True,
        related_name="bidder_restrictions",
    )
    reason = models.TextField()
    restricted_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="restrictions_made",
    )
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Restriction on {self.user}"