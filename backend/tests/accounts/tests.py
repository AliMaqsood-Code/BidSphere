from django.test import Client, TestCase

from accounts.models import Address, User

PASSWORD = "Str0ng!pass99"


class AccountApiTests(TestCase):
    def post(self, url, data=None):
        return self.client.post(
            f"/api/accounts/{url}", data or {}, content_type="application/json"
        )

    def patch(self, url, data):
        return self.client.patch(
            f"/api/accounts/{url}", data, content_type="application/json"
        )

    def register(self, name="ali", password=PASSWORD):
        return self.post(
            "register/",
            {"email": f"{name}@test.com", "username": name, "password": password},
        )

    def add_address(self, label="Home", default=True):
        return self.post("addresses/", {
            "label": label, "recipient_name": "Ali", "phone_number": "0300",
            "address_line_1": "Street 1", "city": "Lahore",
            "country": "Pakistan", "is_default": default,
        })

    def test_register_creates_user_and_profile(self):
        self.assertEqual(self.register().status_code, 201)
        self.assertTrue(hasattr(User.objects.get(), "profile"))

    def test_duplicate_email_is_rejected(self):
        self.register()
        response = self.post(
            "register/",
            {"email": "ALI@test.com", "username": "two", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 400)

    def test_weak_password_is_rejected(self):
        self.assertEqual(self.register(password="123").status_code, 400)

    def test_login_ignores_email_case(self):
        self.register()
        self.client.logout()
        response = self.post("login/", {"email": "ALI@test.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)

    def test_wrong_password(self):
        self.register()
        response = self.post("login/", {"email": "ali@test.com", "password": "no"})
        self.assertEqual(response.status_code, 401)

    def test_profile_needs_login(self):
        self.assertEqual(self.client.get("/api/accounts/me/").status_code, 401)

    def test_user_cannot_make_themselves_staff(self):
        self.register()
        self.patch("me/", {"first_name": "Ali", "is_staff": True})
        user = User.objects.get()
        self.assertEqual(user.first_name, "Ali")
        self.assertFalse(user.is_staff)

    def test_only_one_default_address(self):
        self.register()
        self.add_address("Home")
        self.add_address("Office")
        self.assertEqual(Address.objects.filter(is_default=True).count(), 1)

    def test_cannot_edit_another_users_address(self):
        self.register()
        address_id = self.add_address().json()["id"]
        self.register("sara")
        response = self.patch(f"addresses/{address_id}/", {"city": "Karachi"})
        self.assertEqual(response.status_code, 404)

    def test_only_one_seller_profile(self):
        self.register()
        self.assertEqual(self.post("seller/", {"store_name": "Shop"}).status_code, 201)
        self.assertEqual(self.post("seller/", {"store_name": "Two"}).status_code, 400)

    def test_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            "/api/accounts/login/", {}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 403)