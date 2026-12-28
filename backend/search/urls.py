from django.urls import path

from . import views

urlpatterns = [
    path("searches/", views.searches),
    path("searches/<int:pk>/", views.search_detail),
    path("alerts/", views.alerts),
]