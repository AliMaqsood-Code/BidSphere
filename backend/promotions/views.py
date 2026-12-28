from django.http import JsonResponse
from django.utils import timezone

from config.api import api_view

from .models import Promotion


@api_view(["GET"], login=False)
def promotions(request):
    now = timezone.now()
    items = Promotion.objects.filter(
        is_active=True, starts_at__lte=now, ends_at__gt=now
    ).order_by("ends_at")
    return JsonResponse({"results": [
        {
            "id": p.pk,
            "title": p.title,
            "description": p.description,
            "banner": p.banner_image.url if p.banner_image else None,
            "ends_at": p.ends_at,
        }
        for p in items
    ]})