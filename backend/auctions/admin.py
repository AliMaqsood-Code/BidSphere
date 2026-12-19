from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from . import services
from .models import (
    Auction,
    AuctionAnswer,
    AuctionExtension,
    AuctionQuestion,
    AuctionReport,
    AuctionStatusHistory,
    AuctionWatchlist,
    Collection,
)


class HistoryInline(admin.TabularInline):
    model = AuctionStatusHistory
    extra = 0
    can_delete = False
    readonly_fields = ("old_status", "new_status", "changed_by", "reason", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Auction)
class AuctionAdmin(admin.ModelAdmin):
    list_display = ("title", "seller", "status", "is_featured", "current_price", "start_at", "end_at")
    list_filter = ("status", "is_featured")
    search_fields = ("title",)
    readonly_fields = ("status", "current_price", "approved_by", "approved_at", "winner")
    inlines = [HistoryInline]
    actions = ["submit", "approve", "reject"]

    def _run(self, request, queryset, func, *args):
        for auction in queryset:
            try:
                func(auction, request.user, *args)
                self.message_user(request, f"{auction}: done.")
            except ValidationError as error:
                text = f"{auction}: {' '.join(error.messages)}"
                self.message_user(request, text, messages.ERROR)

    @admin.action(description="Submit for approval")
    def submit(self, request, queryset):
        self._run(request, queryset, services.submit_for_approval)

    @admin.action(description="Approve")
    def approve(self, request, queryset):
        self._run(request, queryset, services.approve)

    @admin.action(description="Reject")
    def reject(self, request, queryset):
        self._run(request, queryset, services.reject, "Rejected by administrator.")


class AnswerInline(admin.StackedInline):
    model = AuctionAnswer


@admin.register(AuctionQuestion)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("auction", "asked_by", "is_visible", "created_at")
    inlines = [AnswerInline]

@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "display_order")
    filter_horizontal = ("auctions",)


admin.site.register([AuctionExtension, AuctionWatchlist, AuctionReport])