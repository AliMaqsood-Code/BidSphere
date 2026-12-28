from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static
from web import live as live_api
from . import dashboard

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/accounts/", include("accounts.urls")),
    path("api/catalog/", include("catalog.urls")),
    path("api/auctions/", include("auctions.urls")),
    path("api/orders/", include("orders.urls")),
    path("api/", include("communications.urls")),
    path("api/", include("moderation.urls")),
    path("api/", include("search.urls")),
    path("api/dashboard/buyer/", dashboard.buyer),
    path("api/dashboard/seller/", dashboard.seller),
    path("api/dashboard/admin/", dashboard.admin_stats),
    path("api/", include("promotions.urls")),
    path("api/admin/", include("moderation.admin_urls")),
    path("", include("web.urls")),
    path("api/live/", live_api.live),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)