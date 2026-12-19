from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from accounts.models import SellerProfile
from catalog.models import Product, unique_slug

User = settings.AUTH_USER_MODEL


class Auction(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending Approval"
        REJECTED = "rejected", "Rejected"
        SCHEDULED = "scheduled", "Scheduled"
        ACTIVE = "active", "Active"
        ENDED = "ended", "Ended"
        SOLD = "sold", "Sold"
        UNSOLD = "unsold", "Unsold"
        CANCELLED = "cancelled", "Cancelled"

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="auctions")
    seller = models.ForeignKey(SellerProfile, on_delete=models.PROTECT, related_name="auctions")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starting_price = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    current_price = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
    minimum_increment = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(1)]
    )
    reserve_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    delivery_fee = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    extension_enabled = models.BooleanField(default=False)
    extension_window_seconds = models.PositiveIntegerField(default=0)
    extension_seconds = models.PositiveIntegerField(default=0)
    max_extensions = models.PositiveIntegerField(default=0)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_auctions",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    winner = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="won_auctions",
    )
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_at__gt=models.F("start_at")),
                name="auction_end_after_start",
            ),
            models.UniqueConstraint(
                fields=["product"],
                condition=models.Q(status="active"),
                name="one_active_auction_per_product",
            ),
        ]

    def clean(self):
        errors = {}
        if self.product_id and self.seller_id:
            if self.product.seller_id != self.seller_id:
                errors["product"] = "The seller does not own this product."
        if self.product_id and self.product.product_type == "digital" and self.delivery_fee:
            errors["delivery_fee"] = "Digital products have no delivery fee."
        if self.extension_enabled and not all(
            [self.extension_window_seconds, self.extension_seconds, self.max_extensions]
        ):
            errors["extension_enabled"] = "Set the window, seconds and maximum."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        before_bidding = (self.Status.DRAFT, self.Status.PENDING, self.Status.REJECTED)
        if self.current_price is None or self.status in before_bidding:
            self.current_price = self.starting_price
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class AuctionStatusHistory(models.Model):
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="status_history")
    old_status = models.CharField(max_length=20, choices=Auction.Status.choices, blank=True)
    new_status = models.CharField(max_length=20, choices=Auction.Status.choices)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "auction status history"

    def __str__(self):
        return f"{self.auction}: {self.old_status} to {self.new_status}"


class AuctionExtension(models.Model):
    triggered_by_bid = models.ForeignKey(
        "bidding.Bid", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="extensions",
    )
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="extensions")
    previous_end_at = models.DateTimeField()
    new_end_at = models.DateTimeField()
    extension_seconds = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.auction} +{self.extension_seconds}s"


class AuctionWatchlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="watchlist")
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="watchers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "auction"], name="unique_watchlist_entry")
        ]

    def __str__(self):
        return f"{self.user} watches {self.auction}"


class AuctionQuestion(models.Model):
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="questions")
    asked_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="auction_questions")
    question_text = models.TextField()
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.question_text[:50]


class AuctionAnswer(models.Model):
    question = models.OneToOneField(
        AuctionQuestion, on_delete=models.CASCADE, related_name="answer"
    )
    answered_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="auction_answers")
    answer_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.question_id and self.answered_by_id:
            seller_user_id = self.question.auction.seller.user_id
            if self.answered_by_id != seller_user_id and not self.answered_by.is_staff:
                raise ValidationError("Only the seller or an administrator can answer.")

    def __str__(self):
        return self.answer_text[:50]


class AuctionReport(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        REVIEWED = "reviewed", "Reviewed"
        DISMISSED = "dismissed", "Dismissed"
        ACTION_TAKEN = "action_taken", "Action Taken"

    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name="reports")
    reported_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="auction_reports")
    reason = models.CharField(max_length=50)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_auction_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.auction}: {self.reason}"

class Collection(models.Model):
    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to="collections/", blank=True)
    auctions = models.ManyToManyField(Auction, blank=True, related_name="collections")
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "title"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.title, 140)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title