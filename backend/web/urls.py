from django.urls import path

from . import buyer_views, seller_views, staff_views, views
from django.views.generic import TemplateView
from .detail import first_image, mask

urlpatterns = [
    path("", views.home, name="home"),
    path("auctions/", views.browse, name="browse"),
    path("collections/", views.collections, name="collections"),
    path("collections/<slug:slug>/", views.collection_detail, name="collection"),
    path("login/", views.login_page, name="login"),
    path("register/", views.register_page, name="register"),
    path("styleguide/", views.styleguide, name="styleguide"),
    path("auctions/<int:pk>/", views.auction_detail, name="auction"),
    path("auctions/<int:pk>/bid/", views.bid_page, name="bid"),
    path("sellers/<int:pk>/", views.seller_profile, name="seller"),
    path("buyer/", buyer_views.overview, name="buyer"),
    path("buyer/bids/", buyer_views.bids, name="buyer-bids"),
    path("buyer/won/", buyer_views.won, name="buyer-won"),
    path("buyer/watchlist/", buyer_views.watchlist, name="buyer-watchlist"),
    path("buyer/orders/", buyer_views.orders, name="buyer-orders"),
    path("buyer/orders/<int:pk>/", buyer_views.order_detail, name="buyer-order"),
    path("buyer/addresses/", buyer_views.addresses, name="buyer-addresses"),
    path("buyer/messages/", buyer_views.messages_page, name="buyer-messages"),
    path("buyer/messages/<int:pk>/", buyer_views.message_thread, name="buyer-thread"),
    path("buyer/notifications/", buyer_views.notifications, name="buyer-notifications"),
    path("buyer/searches/", buyer_views.searches, name="buyer-searches"),
    path("buyer/reviews/", buyer_views.reviews, name="buyer-reviews"),
    path("buyer/settings/", buyer_views.settings_page, name="buyer-settings"),
    path("seller/start/", seller_views.start, name="seller-start"),
    path("seller/", seller_views.overview, name="seller"),
    path("seller/products/", seller_views.products, name="seller-products"),
    path("seller/products/new/", seller_views.product_form, name="seller-product-new"),
    path("seller/products/<int:pk>/edit/", seller_views.product_form, name="seller-product-edit"),
    path("seller/auctions/", seller_views.auctions, name="seller-auctions"),
    path("seller/auctions/new/", seller_views.auction_form, name="seller-auction-new"),
    path("seller/auctions/<int:pk>/edit/", seller_views.auction_form, name="seller-auction-edit"),
    path("seller/verification/", seller_views.verification, name="seller-verification"),
    path("seller/orders/", seller_views.orders, name="seller-orders"),
    path("seller/orders/<int:pk>/", seller_views.order_detail, name="seller-order"),
    path("seller/bidding/", seller_views.bidding, name="seller-bidding"),
    path("seller/reviews/", seller_views.reviews, name="seller-reviews"),
    path("seller/profile/", seller_views.profile, name="seller-profile"),
    path("staff/", staff_views.overview, name="staff"),
    path("staff/auctions/", staff_views.auctions, name="staff-auctions"),
    path("staff/sellers/", staff_views.sellers, name="staff-sellers"),
    path("staff/sellers/<int:pk>/", staff_views.seller_page, name="staff-seller"),
    path("staff/reports/", staff_views.reports, name="staff-reports"),
    path("staff/disputes/", staff_views.disputes, name="staff-disputes"),
    path("staff/disputes/<int:pk>/", staff_views.dispute_page, name="staff-dispute"),
    path("staff/restrictions/", staff_views.restrictions, name="staff-restrictions"),
    path("staff/users/", staff_views.users, name="staff-users"),
    path("staff/categories/", staff_views.categories, name="staff-categories"),
    path("staff/brands/", staff_views.brands, name="staff-brands"),
    path("staff/coupons/", staff_views.coupons, name="staff-coupons"),
    path("staff/promotions/", staff_views.promotions, name="staff-promotions"),
    path("staff/logs/", staff_views.logs, name="staff-logs"),
    path("help/", TemplateView.as_view(template_name="pages/help.html", extra_context={
        "crumbs": [("Home", "/"), ("Help", "")]}), name="help"),
    path("auction-rules/", TemplateView.as_view(template_name="pages/rules.html", extra_context={
        "crumbs": [("Home", "/"), ("Auction rules", "")]}), name="auction-rules"),
    path("about/", TemplateView.as_view(template_name="pages/about.html", extra_context={
        "crumbs": [("Home", "/"), ("About", "")]}), name="about"),
    path("contact/", TemplateView.as_view(template_name="pages/contact.html", extra_context={
        "crumbs": [("Home", "/"), ("Contact", "")]}), name="contact"),
    path("terms/", TemplateView.as_view(template_name="pages/terms.html", extra_context={
        "crumbs": [("Home", "/"), ("Terms", "")]}), name="terms"),
    path("privacy/", TemplateView.as_view(template_name="pages/privacy.html", extra_context={
        "crumbs": [("Home", "/"), ("Privacy", "")]}), name="privacy"),
]