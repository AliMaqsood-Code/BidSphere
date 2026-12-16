import uuid

from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


def order_number():
    return f"BS-{uuid.uuid4().hex[:12].upper()}"


def invoice_number():
    return f"INV-{uuid.uuid4().hex[:12].upper()}"


def money(**kwargs):
    return models.DecimalField(max_digits=12, decimal_places=2, **kwargs)


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Pending Payment"
        CONFIRMED = "confirmed", "Confirmed"
        PROCESSING = "processing", "Processing"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        DISPUTED = "disputed", "Disputed"

    order_number = models.CharField(max_length=30, unique=True, default=order_number, editable=False)
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="orders")
    seller = models.ForeignKey("accounts.SellerProfile", on_delete=models.PROTECT, related_name="orders")
    auction = models.OneToOneField("auctions.Auction", on_delete=models.PROTECT, related_name="order")
    subtotal = money()
    delivery_fee = money(default=0)
    discount_amount = money(default=0)
    total_amount = money(editable=False)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.PENDING_PAYMENT)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_amount__gte=0), name="order_total_not_negative"
            )
        ]

    def save(self, *args, **kwargs):
        self.total_amount = self.subtotal + self.delivery_fee - self.discount_amount
        super().save(*args, **kwargs)

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.SET_NULL, null=True, blank=True
    )
    product_name = models.CharField(max_length=200)
    product_type = models.CharField(max_length=20)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = money()
    line_total = money()

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH_ON_DELIVERY = "cash_on_delivery", "Cash on Delivery"
        CASH_COLLECTION = "cash_collection", "Cash on Collection"
        IN_PERSON = "in_person_cash", "In-person Cash"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RECEIVED = "received", "Received"
        CONFIRMED = "confirmed", "Confirmed"
        DISPUTED = "disputed", "Disputed"
        CANCELLED = "cancelled", "Cancelled"

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=30, choices=Method.choices)
    amount = money()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reference = models.CharField(max_length=100, blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.order} - {self.amount}"


class CashPaymentConfirmation(models.Model):
    payment = models.OneToOneField(Payment, on_delete=models.CASCADE, related_name="confirmation")
    confirmed_by = models.ForeignKey(User, on_delete=models.PROTECT)
    confirmation_note = models.TextField(blank=True)
    confirmed_at = models.DateTimeField(auto_now_add=True)
    buyer_acknowledged = models.BooleanField(default=False)
    buyer_acknowledged_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Confirmation for {self.payment}"


class PaymentStatusHistory(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="history")
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "payment status history"


class Shipment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PACKED = "packed", "Packed"
        SHIPPED = "shipped", "Shipped"
        IN_TRANSIT = "in_transit", "In Transit"
        DELIVERED = "delivered", "Delivered"
        RETURNED = "returned", "Returned"

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="shipment")
    carrier_name = models.CharField(max_length=100, blank=True)
    tracking_number = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Shipment for {self.order}"


class ShipmentTrackingEvent(models.Model):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=30)
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    event_at = models.DateTimeField()
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["event_at"]


class DeliveryAddressSnapshot(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="address")
    recipient_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20)
    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state_or_region = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.recipient_name}, {self.city}"


class Invoice(models.Model):
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="invoice")
    invoice_number = models.CharField(max_length=30, unique=True, default=invoice_number, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    subtotal = money()
    delivery_fee = money(default=0)
    discount_amount = money(default=0)
    total_amount = money()
    document = models.FileField(upload_to="invoices/", blank=True)

    def __str__(self):
        return self.invoice_number


class ReturnRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        COMPLETED = "completed", "Completed"

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="returns")
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="return_requests")
    reason = models.CharField(max_length=50)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_returns"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class DigitalDeliveryAccess(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.PROTECT, related_name="accesses")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="digital_accesses")
    asset_version = models.ForeignKey("catalog.DigitalAssetVersion", on_delete=models.PROTECT)
    access_token = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    is_active = models.BooleanField(default=True)
    granted_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    download_count = models.PositiveIntegerField(default=0)
    last_downloaded_at = models.DateTimeField(null=True, blank=True)