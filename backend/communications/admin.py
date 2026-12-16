from django.contrib import admin

from . import models

admin.site.register(
    [
        models.Conversation, models.Message, models.Notification,
        models.NotificationPreference, models.Review, models.ReviewResponse,
    ]
)