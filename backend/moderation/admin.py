from django.contrib import admin

from . import services
from .models import AdminActionLog, Dispute, DisputeMessage, UserReport


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ("order", "opened_by", "status", "created_at")
    readonly_fields = ("status", "resolved_at")
    actions = ["resolve"]

    @admin.action(description="Resolve")
    def resolve(self, request, queryset):
        for dispute in queryset.exclude(status__in=services.CLOSED):
            services.resolve_dispute(dispute, request.user, "Resolved by administrator.")


@admin.register(AdminActionLog)
class LogAdmin(admin.ModelAdmin):
    list_display = ("admin_user", "action_type", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([DisputeMessage, UserReport])