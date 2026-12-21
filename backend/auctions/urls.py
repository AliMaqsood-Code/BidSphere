from django.urls import path

from bidding import views as bidding

from . import views

urlpatterns = [
    path("", views.auction_list),
    path("<int:pk>/", views.auction_detail),
    path("<int:pk>/submit/", views.submit),
    path("<int:pk>/watch/", views.watch),
    path("<int:pk>/questions/", views.ask),
    path("<int:pk>/bids/", bidding.bids),
    path("<int:pk>/auto-bid/", bidding.auto_bid),
    path("questions/<int:pk>/answer/", views.answer),
    path("<int:pk>/live/", views.live),
    path("<int:pk>/cancel/", views.cancel),
]