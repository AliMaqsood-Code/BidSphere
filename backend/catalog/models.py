from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils.text import slugify

from accounts.models import SellerProfile, private_storage


def unique_slug(instance, value, max_length):
    base = slugify(value)[: max_length - 8] or "item"
    slug, number = base, 2
    others = type(instance).objects.exclude(pk=instance.pk)
    while others.filter(slug=slug).exists():
        slug = f"{base}-{number}"
        number += 1
    return slug


def validate_file_size(file):
    if file.size > 100 * 1024 * 1024:
        raise ValidationError("File must be 100 MB or smaller.")


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="children",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def clean(self):
        parent = self.parent
        while parent and self.pk:
            if parent.pk == self.pk:
                raise ValidationError({"parent": "A category cannot be inside itself."})
            parent = parent.parent

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name, 120)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="brands/", blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name, 140)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    class ProductType(models.TextChoices):
        PHYSICAL = "physical", "Physical"
        DIGITAL = "digital", "Digital"

    class Condition(models.TextChoices):
        NEW = "new", "New"
        USED = "used", "Used"
        REFURBISHED = "refurbished", "Refurbished"

    seller = models.ForeignKey(
        SellerProfile, on_delete=models.PROTECT, related_name="products"
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    brand = models.ForeignKey(
        Brand, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="products",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField()
    product_type = models.CharField(max_length=20, choices=ProductType.choices)
    condition = models.CharField(max_length=30, choices=Condition.choices, blank=True)
    stock_quantity = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self, self.name, 220)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/")
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["product"],
                condition=models.Q(is_primary=True),
                name="one_primary_image_per_product",
            )
        ]

    def __str__(self):
        return f"Image of {self.product}"


class ProductAttribute(models.Model):
    class DataType(models.TextChoices):
        TEXT = "text", "Text"
        NUMBER = "number", "Number"
        BOOLEAN = "boolean", "Boolean"
        DATE = "date", "Date"

    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, null=True, blank=True,
        related_name="attributes",
    )
    name = models.CharField(max_length=100)
    data_type = models.CharField(
        max_length=20, choices=DataType.choices, default=DataType.TEXT
    )
    is_required = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["category", "name"], name="unique_attribute_per_category"
            ),
            models.UniqueConstraint(
                fields=["name"],
                condition=models.Q(category__isnull=True),
                name="unique_global_attribute",
            ),
        ]

    def __str__(self):
        return self.name


class ProductAttributeValue(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="attribute_values"
    )
    attribute = models.ForeignKey(
        ProductAttribute, on_delete=models.PROTECT, related_name="values"
    )
    value = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "attribute"], name="unique_product_attribute"
            )
        ]

    def clean(self):
        if not self.attribute_id:
            return
        data_type = self.attribute.data_type
        value = self.value.strip()
        try:
            if data_type == "number":
                Decimal(value)
            elif data_type == "date":
                date.fromisoformat(value)
            elif data_type == "boolean" and value.lower() not in ("yes", "no"):
                raise ValueError
        except (ValueError, InvalidOperation):
            raise ValidationError({"value": f"Enter a valid {data_type} value."})

    def __str__(self):
        return f"{self.attribute}: {self.value}"


class DigitalAsset(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="digital_assets"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    current_version = models.ForeignKey(
        "DigitalAssetVersion", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.product_id and self.product.product_type != Product.ProductType.DIGITAL:
            raise ValidationError({"product": "Only digital products can have assets."})
        if self.current_version and self.current_version.asset_id != self.pk:
            raise ValidationError(
                {"current_version": "This version belongs to another asset."}
            )

    def __str__(self):
        return self.title


class DigitalAssetVersion(models.Model):
    asset = models.ForeignKey(
        DigitalAsset, on_delete=models.CASCADE, related_name="versions"
    )
    version_number = models.PositiveIntegerField()
    file = models.FileField(
        upload_to="digital_assets/",
        storage=private_storage,
        validators=[
            FileExtensionValidator(["zip", "pdf", "epub", "mp3", "mp4", "png", "jpg"]),
            validate_file_size,
        ],
    )
    file_size = models.PositiveBigIntegerField(null=True, blank=True, editable=False)
    checksum = models.CharField(max_length=128, blank=True)
    change_notes = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "version_number"], name="unique_asset_version"
            )
        ]

    def save(self, *args, **kwargs):
        if self.file:
            self.file_size = self.file.size
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.asset} v{self.version_number}"