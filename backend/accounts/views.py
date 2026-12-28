from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie


from config.api import api_view, error, text
from .forms import LogoForm

from .models import Address, SellerProfile, User, UserProfile, SellerVerificationDocument

ADDRESS_FIELDS = [
    "label", "recipient_name", "phone_number", "address_line_1",
    "address_line_2", "city", "state_or_region", "postal_code", "country",
]


def user_data(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    seller = SellerProfile.objects.filter(user=user).first()
    return {
        "id": user.pk,
        "email": user.email,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "phone_number": user.phone_number,
        "bio": profile.bio,
        "preferred_contact_method": profile.preferred_contact_method,
        "seller": seller_data(seller) if seller else None,
    }


def seller_data(seller):
    return {
        "store_name": seller.store_name,
        "store_description": seller.store_description,
        "verification_status": seller.verification_status,
        "is_suspended": seller.is_suspended,
    }


def address_data(address):
    data = {field: getattr(address, field) for field in ADDRESS_FIELDS}
    data.update(id=address.pk, is_default=address.is_default)
    return data


@ensure_csrf_cookie
@api_view(["GET"], login=False)
def csrf(request):
    return JsonResponse({"ok": True})


@api_view(["POST"], login=False)
def register(request):
    data = request.data
    password = str(data.get("password", ""))
    user = User(
        email=text(data.get("email")).lower(),
        username=text(data.get("username")),
    )
    validate_password(password, user)
    user.set_password(password)
    user.full_clean()
    with transaction.atomic():
        user.save()
        UserProfile.objects.create(user=user)
    login(request, user)
    return JsonResponse(user_data(user), status=201)


@api_view(["POST"], login=False)
def login_view(request):
    user = authenticate(
        request,
        username=text(request.data.get("email")),
        password=str(request.data.get("password", "")),
    )
    if user is None:
        return error("Wrong email or password.", 401)
    login(request, user)
    return JsonResponse(user_data(user))


@api_view(["POST"])
def logout_view(request):
    logout(request)
    return JsonResponse({"ok": True})


@api_view(["GET", "PATCH"])
def me(request):
    user = request.user
    if request.method == "PATCH":
        profile, _ = UserProfile.objects.get_or_create(user=user)
        for field in ("first_name", "last_name", "phone_number"):
            if field in request.data:
                setattr(user, field, text(request.data[field]))
        for field in ("bio", "preferred_contact_method"):
            if field in request.data:
                setattr(profile, field, text(request.data[field]))
        with transaction.atomic():
            user.full_clean()
            profile.full_clean()
            user.save()
            profile.save()
    return JsonResponse(user_data(user))


@transaction.atomic
def save_address(address, data):
    for field in ADDRESS_FIELDS:
        if field in data:
            setattr(address, field, text(data[field]))
    if "is_default" in data:
        address.is_default = data["is_default"] is True
    if address.is_default:
        Address.objects.filter(user=address.user, is_default=True).exclude(
            pk=address.pk
        ).update(is_default=False)
    address.full_clean()
    address.save()
    return address


@api_view(["GET", "POST"])
def addresses(request):
    if request.method == "POST":
        address = save_address(Address(user=request.user), request.data)
        return JsonResponse(address_data(address), status=201)
    results = [address_data(a) for a in request.user.addresses.all()]
    return JsonResponse({"results": results})


@api_view(["PATCH", "DELETE"])
def address_detail(request, pk):
    address = request.user.addresses.get(pk=pk)
    if request.method == "DELETE":
        address.delete()
        return JsonResponse({"ok": True})
    return JsonResponse(address_data(save_address(address, request.data)))


@api_view(["POST", "PATCH"])
def become_seller(request):
    if request.method == "PATCH":
        seller = SellerProfile.objects.get(user=request.user)
        for field in ("store_name", "store_description"):
            if field in request.data:
                setattr(seller, field, text(request.data[field]))
        seller.full_clean()
        seller.save()
        return JsonResponse(seller_data(seller))
    if SellerProfile.objects.filter(user=request.user).exists():
        raise ValidationError("You already have a seller profile.")
    seller = SellerProfile(
        user=request.user,
        store_name=text(request.data.get("store_name")),
        store_description=text(request.data.get("store_description")),
    )
    seller.full_clean()
    seller.save()
    return JsonResponse(seller_data(seller), status=201)


@api_view(["POST"])
def seller_logo(request):
    seller = SellerProfile.objects.get(user=request.user)
    form = LogoForm(request.POST, request.FILES)
    if not form.is_valid():
        raise ValidationError(form.errors.as_data())
    seller.store_logo = form.cleaned_data["logo"]
    seller.save()
    return JsonResponse(seller_data(seller))

@api_view(["GET", "POST"])
@transaction.atomic
def seller_documents(request):
    seller = SellerProfile.objects.get(user=request.user)
    if request.method == "POST":
        file = request.FILES.get("file")
        if file and file.size > 5 * 1024 * 1024:
            raise ValidationError("File must be 5 MB or smaller.")
        document = SellerVerificationDocument(
            seller=seller, document_file=file,
            document_type=text(request.POST.get("document_type")),
        )
        document.full_clean()
        document.save()
        if seller.verification_status == "rejected":
            seller.verification_status = "pending"
            seller.save()
    results = seller.documents.values("id", "document_type", "status", "admin_note")
    return JsonResponse({"results": list(results)})

@api_view(["POST"])
def change_password(request):
    user = request.user
    current = str(request.data.get("current_password", ""))
    new = str(request.data.get("new_password", ""))
    confirm = str(request.data.get("confirm_password", ""))
    if not user.check_password(current):
        raise ValidationError({"current_password": "Your current password is wrong."})
    if new != confirm:
        raise ValidationError({"confirm_password": "The two passwords do not match."})
    try:
        validate_password(new, user)
    except ValidationError as error:
        raise ValidationError({"new_password": error.messages})
    user.set_password(new)
    user.save()
    update_session_auth_hash(request, user)
    return JsonResponse({"ok": True})