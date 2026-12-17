from django.core.exceptions import ValidationError
from django.http import JsonResponse

from config.api import api_view, require_seller, text, to_int
from django.db import transaction

from .models import DigitalAsset, DigitalAssetVersion

from .forms import ProductImageForm
from .models import Category, Product

LOCKED = ["pending", "scheduled", "active", "ended", "sold"]


def product_data(product):
    return {
        "id": product.pk,
        "name": product.name,
        "description": product.description,
        "category_id": product.category_id,
        "brand_id": product.brand_id,
        "product_type": product.product_type,
        "condition": product.condition,
        "images": [image.image.url for image in product.images.all()],
    }


def save_product(product, data):
    for field in ("name", "description", "product_type", "condition"):
        if field in data:
            setattr(product, field, text(data[field]))
    if "category_id" in data:
        product.category_id = to_int(data["category_id"])
    if "brand_id" in data:
        brand = data["brand_id"]
        product.brand_id = None if brand in (None, "") else to_int(brand)
    product.full_clean()
    product.save()
    return product


def editable_product(user, pk):
    product = require_seller(user).products.get(pk=pk)
    if product.auctions.filter(status__in=LOCKED).exists():
        raise ValidationError("This product is in an auction and cannot be changed.")
    return product


@api_view(["GET"], login=False)
def categories(request):
    results = Category.objects.filter(is_active=True).values("id", "name", "parent_id")
    return JsonResponse({"results": list(results)})


@api_view(["GET", "POST"])
def products(request):
    seller = require_seller(request.user)
    if request.method == "POST":
        product = save_product(Product(seller=seller), request.data)
        return JsonResponse(product_data(product), status=201)
    return JsonResponse({"results": [product_data(p) for p in seller.products.all()]})


@api_view(["PATCH"])
def product_detail(request, pk):
    product = save_product(editable_product(request.user, pk), request.data)
    return JsonResponse(product_data(product))


@api_view(["POST"])
def product_images(request, pk):
    product = editable_product(request.user, pk)
    form = ProductImageForm(request.POST, request.FILES)
    if not form.is_valid():
        raise ValidationError(form.errors.as_data())
    image = form.save(commit=False)
    image.product = product
    image.is_primary = not product.images.exists()
    image.save()
    return JsonResponse(product_data(product), status=201)

@api_view(["POST"])
@transaction.atomic
def product_assets(request, pk):
    product = editable_product(request.user, pk)
    if product.product_type != "digital":
        raise ValidationError("Only digital products can have files.")
    title = text(request.POST.get("title"))
    asset = product.digital_assets.filter(title=title).first()
    if asset is None:
        asset = DigitalAsset(product=product, title=title)
        asset.full_clean()
        asset.save()
    last = asset.versions.order_by("-version_number").first()
    version = DigitalAssetVersion(
        asset=asset,
        version_number=last.version_number + 1 if last else 1,
        file=request.FILES.get("file"),
        change_notes=text(request.POST.get("change_notes")),
    )
    version.full_clean()
    version.save()
    asset.current_version = version
    asset.save()
    return JsonResponse(
        {"asset_id": asset.pk, "version": version.version_number}, status=201
    )