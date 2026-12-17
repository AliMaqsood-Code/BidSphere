from django.urls import path

from . import admin_api as v

urlpatterns = [
    path("auctions/", v.auction_queue),
    path("auctions/<int:pk>/<slug:name>/", v.auction_action),
    path("sellers/", v.seller_list),
    path("sellers/<int:pk>/documents/", v.seller_documents),
    path("sellers/<int:pk>/<slug:name>/", v.seller_action),
    path("documents/<int:pk>/file/", v.document_file),
    path("documents/<int:pk>/<slug:name>/", v.document_action),
    path("reports/", v.report_list),
    path("reports/<slug:kind>/<int:pk>/<slug:name>/", v.report_action),
    path("restrictions/", v.restrictions),
    path("restrictions/<int:pk>/lift/", v.lift_restriction),
    path("users/", v.user_list),
    path("users/<int:pk>/<slug:name>/", v.user_action),
    path("logs/", v.activity_log),
    path("categories/", v.category_list),
    path("categories/<int:pk>/", v.category_item),
    path("brands/", v.brand_list),
    path("brands/<int:pk>/", v.brand_item),
    path("coupons/", v.coupon_list),
    path("coupons/<int:pk>/", v.coupon_item),
    path("promotions/", v.promotion_list),
    path("promotions/<int:pk>/", v.promotion_item),
]