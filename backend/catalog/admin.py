from django.contrib import admin

from .models import (
    Brand,
    Category,
    DigitalAsset,
    DigitalAssetVersion,
    Product,
    ProductAttribute,
    ProductAttributeValue,
    ProductImage,
)


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class AttributeValueInline(admin.TabularInline):
    model = ProductAttributeValue
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "seller", "category", "product_type", "is_active")
    list_filter = ("product_type", "is_active", "category")
    search_fields = ("name", "description")
    inlines = [ProductImageInline, AttributeValueInline]


class VersionInline(admin.TabularInline):
    model = DigitalAssetVersion
    extra = 1


@admin.register(DigitalAsset)
class DigitalAssetAdmin(admin.ModelAdmin):
    list_display = ("title", "product", "is_active")
    inlines = [VersionInline]


admin.site.register([Category, Brand, ProductAttribute])