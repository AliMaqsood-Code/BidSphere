from django.contrib import admin

from . import models

admin.site.register(
    [
        models.Order, models.OrderItem, models.Payment,
        models.CashPaymentConfirmation, models.PaymentStatusHistory,
        models.Shipment, models.ShipmentTrackingEvent,
        models.DeliveryAddressSnapshot, models.Invoice,
        models.ReturnRequest, models.DigitalDeliveryAccess,
    ]
)