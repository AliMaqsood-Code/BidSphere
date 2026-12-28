from django.urls import path

from . import returns, views

urlpatterns = [
    path("", views.order_list),
    path("downloads/", views.downloads),
    path("downloads/<uuid:token>/", views.download, name="download"),
    path("<int:pk>/", views.order_detail),
    path("<int:pk>/return/", returns.request_return),
    path("<int:pk>/<slug:name>/", views.order_action),
    path("returns/<int:pk>/<slug:name>/", returns.review_return),
]