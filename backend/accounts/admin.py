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


admin.site.register(
    [UserProfile, Address, SellerProfile, SellerVerificationDocument]
)