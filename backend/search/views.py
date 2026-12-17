from django.core.exceptions import ValidationError
from django.http import JsonResponse

from config.api import api_view, text, to_int

from .models import SavedSearch, SearchAlert


@api_view(["GET", "POST"])
def searches(request):
    if request.method == "POST":
        data = request.data
        product_type = text(data.get("product_type"))
        if product_type not in ("", "physical", "digital"):
            raise ValidationError("Unknown product type.")
        category = data.get("category_id")
        search = SavedSearch(
            user=request.user,
            name=text(data.get("name")),
            query_text=text(data.get("query_text")),
            category_id=to_int(category) if category else None,
            product_type=product_type,
            minimum_price=data.get("minimum_price") or None,
            maximum_price=data.get("maximum_price") or None,
            is_alert_enabled=data.get("is_alert_enabled") is True,
        )
        search.full_clean()
        search.save()
        return JsonResponse({"id": search.pk}, status=201)
    fields = ("id", "name", "query_text", "is_alert_enabled")
    results = request.user.saved_searches.values(*fields)
    return JsonResponse({"results": list(results)})


@api_view(["PATCH", "DELETE"])
def search_detail(request, pk):
    search = request.user.saved_searches.get(pk=pk)
    if request.method == "DELETE":
        search.delete()
    else:
        search.is_alert_enabled = request.data.get("is_alert_enabled") is True
        search.save()
    return JsonResponse({"ok": True})


@api_view(["GET"])
def alerts(request):
    items = SearchAlert.objects.filter(saved_search__user=request.user)
    results = list(items.order_by("-id").values("id", "auction_id", "is_seen")[:50])
    items.update(is_seen=True)
    return JsonResponse({"results": results})