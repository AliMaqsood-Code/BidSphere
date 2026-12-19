from django.urls import path

from . import views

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
]