from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

User = settings.AUTH_USER_MODEL


class SavedSearch(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="saved_searches")
    name = models.CharField(max_length=100)
    query_text = models.CharField(max_length=200, blank=True)
    category = models.ForeignKey(
        "catalog.Category", on_delete=models.SET_NULL, null=True, blank=True
    )
    product_type = models.CharField(max_length=20, blank=True)
    minimum_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    maximum_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    is_alert_enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        low, high = self.minimum_price, self.maximum_price
        if low is not None and high is not None and low > high:
            raise ValidationError("Minimum price cannot exceed maximum price.")

    def __str__(self):
        return self.name


class SearchAlert(models.Model):
    saved_search = models.ForeignKey(
        SavedSearch, on_delete=models.CASCADE, related_name="alerts"
    )
    auction = models.ForeignKey(
        "auctions.Auction", on_delete=models.SET_NULL, null=True, blank=True
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True
    )
    notification = models.ForeignKey(
        "communications.Notification", on_delete=models.SET_NULL, null=True, blank=True
    )
    matched_at = models.DateTimeField(auto_now_add=True)
    is_seen = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(auction__isnull=False)
                | models.Q(product__isnull=False),
                name="alert_has_listing",
            ),
            models.UniqueConstraint(
                fields=["saved_search", "auction"], name="unique_alert_per_auction"
            ),
        ]