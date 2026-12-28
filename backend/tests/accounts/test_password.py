from config.factories import MarketplaceTestCase

NEW = "N3w!Secret-77"


class PasswordTests(MarketplaceTestCase):
    def change(self, current="pass12345", new=NEW, confirm=None):
        self.client.force_login(self.buyer)
        return self.client.post(
            "/api/accounts/password/",
            {"current_password": current, "new_password": new,
             "confirm_password": NEW if confirm is None else confirm},
            content_type="application/json",
        )

    def test_success_changes_the_password_and_keeps_the_session(self):
        self.assertEqual(self.change().status_code, 200)
        self.buyer.refresh_from_db()
        self.assertTrue(self.buyer.check_password(NEW))
        self.assertEqual(self.client.get("/api/accounts/me/").status_code, 200)

    def test_wrong_current_password(self):
        response = self.change(current="nope")
        self.assertEqual(response.status_code, 400)
        self.assertIn("current_password", response.json()["error"])

    def test_confirmation_must_match(self):
        response = self.change(confirm="different")
        self.assertEqual(response.status_code, 400)
        self.assertIn("confirm_password", response.json()["error"])

    def test_weak_password_is_rejected(self):
        response = self.change(new="123", confirm="123")
        self.assertEqual(response.status_code, 400)
        self.assertIn("new_password", response.json()["error"])
        self.buyer.refresh_from_db()
        self.assertTrue(self.buyer.check_password("pass12345"))

    def test_login_is_required(self):
        response = self.client.post("/api/accounts/password/", {}, content_type="application/json")
        self.assertEqual(response.status_code, 401)

    def test_settings_page_has_the_form(self):
        self.client.force_login(self.buyer)
        html = self.client.get("/buyer/settings/").content.decode()
        self.assertIn("/api/accounts/password/", html)