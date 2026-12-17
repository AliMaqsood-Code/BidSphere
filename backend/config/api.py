import json
from functools import wraps

from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods


def error(message, status):
    return JsonResponse({"error": message}, status=status)


def read_data(request):
    if request.content_type != "application/json" or not request.body:
        return {}
    try:
        data = json.loads(request.body)
    except ValueError:
        raise ValidationError("Invalid JSON.")
    if not isinstance(data, dict):
        raise ValidationError("Send a JSON object.")
    return data


def text(value):
    return "" if value is None else str(value).strip()


def api_view(methods, login=True):
    def decorator(view):
        @require_http_methods(methods)
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if login and not request.user.is_authenticated:
                return error("Please log in.", 401)
            try:
                request.data = read_data(request)
                return view(request, *args, **kwargs)
            except ValidationError as exc:
                detail = (
                    exc.message_dict if hasattr(exc, "error_dict") else exc.messages
                )
                return error(detail, 400)
            except PermissionDenied as exc:
                return error(str(exc) or "Not allowed.", 403)
            except ObjectDoesNotExist:
                return error("Not found.", 404)

        return wrapper

    return decorator


from decimal import Decimal, InvalidOperation


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError("Enter a valid number.")


def parse_amount(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValidationError("Enter a valid amount.")
    if (
        not amount.is_finite()
        or not 0 < amount < 10**10
        or amount.as_tuple().exponent < -2
    ):
        raise ValidationError("Enter a valid amount.")
    return amount


def require_seller(user):
    seller = getattr(user, "seller_profile", None)
    if seller is None or seller.is_suspended:
        raise PermissionDenied("An active seller profile is required.")
    return seller