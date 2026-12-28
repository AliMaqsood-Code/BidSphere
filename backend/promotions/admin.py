from django.contrib import admin

from .models import Coupon, Promotion, PromotionRedemption


@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):
    list_display = ("title", "starts_at", "ends_at", "is_active")
    exclude = ("created_by",)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


admin.site.register([Coupon, PromotionRedemption])