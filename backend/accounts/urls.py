from django.urls import path

from . import views

urlpatterns = [
    path("csrf/", views.csrf),
    path("register/", views.register),
    path("login/", views.login_view),
    path("logout/", views.logout_view),
    path("me/", views.me),
    path("addresses/", views.addresses),
    path("addresses/<int:pk>/", views.address_detail),
    path("seller/", views.become_seller),
    path("seller/logo/", views.seller_logo),
    path("seller/documents/", views.seller_documents),
    path("password/", views.change_password),
]