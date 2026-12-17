from django.urls import path

from . import views

urlpatterns = [
    path("conversations/", views.conversations),
    path("conversations/<int:pk>/", views.conversation_detail),
    path("notifications/", views.notifications),
    path("notifications/read-all/", views.read_all),
    path("notifications/preferences/", views.preferences),
    path("reviews/", views.reviews),
    path("reviews/<int:pk>/response/", views.review_response),
    path("sellers/<int:pk>/", views.seller_page),
]