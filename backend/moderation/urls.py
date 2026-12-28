from django.urls import path

from . import views

urlpatterns = [
    path("disputes/", views.disputes),
    path("disputes/<int:pk>/", views.dispute_detail),
    path("disputes/<int:pk>/resolve/", views.resolve),
    path("reports/users/", views.report_user),
    path("reports/auctions/", views.report_auction),
]