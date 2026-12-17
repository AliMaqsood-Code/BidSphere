from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Address,
    SellerProfile,
    SellerVerificationDocument,
    User,
    UserProfile,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("email", "username", "is_staff", "is_active")
    ordering = ("email",)
    fieldsets = UserAdmin.fieldsets + (("Contact", {"fields": ("phone_number",)}),)
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "username",
                    "usable_password",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


from django.utils import timezone


@admin.register(SellerProfile)
class SellerAdmin(admin.ModelAdmin):
    list_display = ("store_name", "user", "verification_status", "is_suspended")
    list_filter = ("verification_status", "is_suspended")
    actions = ["approve", "reject"]

    @admin.action(description="Approve sellers")
    def approve(self, request, queryset):
        queryset.update(verification_status="approved", verified_at=timezone.now())

    @admin.action(description="Reject sellers")
    def reject(self, request, queryset):
        queryset.update(verification_status="rejected", verified_at=None)


admin.site.register([UserProfile, Address, SellerVerificationDocument])