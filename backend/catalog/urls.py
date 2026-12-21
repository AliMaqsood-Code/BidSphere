from django.urls import path

from . import views

urlpatterns = [
    path("categories/", views.categories),
    path("products/", views.products),
    path("products/<int:pk>/", views.product_detail),
    path("products/<int:pk>/images/", views.product_images),
    path("products/<int:pk>/assets/", views.product_assets),
    path("products/<int:pk>/images/<int:image_id>/", views.product_image),
    path("products/<int:pk>/images/<int:image_id>/primary/", views.image_primary),
]