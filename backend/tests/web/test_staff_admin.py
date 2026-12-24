from datetime import timedelta

from django.utils import timezone

from accounts.models import User
from catalog.models import Brand, Category, Product
from config.factories import MarketplaceTestCase
from moderation.services import log_action
from promotions.models import Coupon, Promotion

PAGES = ["/staff/users/", "/staff/categories/", "/staff/brands/",
         "/staff/coupons/", "/staff/promotions/", "/staff/logs/"]


class AdminCase(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        self.boss = User.objects.create_superuser("boss", "boss@test.com", "pass12345")
        self.client.force_login(self.boss)

    def html(self, url):
        return self.client.get(url).content.decode()


class AccessTests(AdminCase):
    def test_moderators_and_visitors_are_kept_out(self):
        self.client.logout()
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.admin)
        for url in PAGES:
            self.assertRedirects(self.client.get(url), "/staff/", fetch_redirect_response=False)

    def test_administrators_open_every_page(self):
        for url in PAGES:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_navigation_matches_the_role(self):
        self.assertNotIn("Soon", self.html("/staff/"))
        self.client.force_login(self.admin)
        self.assertNotIn("<span>Users</span>", self.html("/staff/"))


class UserTests(AdminCase):
    def test_roles_and_tabs(self):
        self.other.is_active = False
        self.other.save()
        staff = self.html("/staff/users/?tab=staff")
        self.assertIn(self.admin.email, staff)
        self.assertIn(self.boss.email, staff)
        self.assertNotIn(self.buyer.email, staff)
        sellers = self.html("/staff/users/?tab=sellers")
        self.assertIn(self.owner.email, sellers)
        self.assertNotIn(self.buyer.email, sellers)
        self.assertIn(self.other.email, self.html("/staff/users/?tab=inactive"))

    def test_actions_are_hidden_for_administrators_and_yourself(self):
        html = self.html("/staff/users/")
        self.assertIn(f"/api/admin/users/{self.buyer.pk}/make-moderator/", html)
        self.assertIn(f"/api/admin/users/{self.admin.pk}/remove-moderator/", html)
        self.assertNotIn(f"/api/admin/users/{self.boss.pk}/", html)

    def test_search(self):
        html = self.html("/staff/users/?q=owner")
        self.assertIn(self.owner.email, html)
        self.assertNotIn(self.buyer.email, html)

    def test_pagination(self):
        for number in range(30):
            User.objects.create_user(f"extra{number}", f"extra{number}@test.com", "pass12345")
        self.assertEqual(self.html("/staff/users/").count('class="user-row"'), 25)
        self.assertEqual(self.html("/staff/users/?page=2").count('class="user-row"'), 10)


class CatalogPageTests(AdminCase):
    def test_category_tree_and_product_counts(self):
        child = Category.objects.create(name="Lenses", parent=self.category)
        Product.objects.create(
            seller=self.seller, category=child, name="Zoom", description="x",
            product_type="physical",
        )
        html = self.html("/staff/categories/")
        self.assertLess(html.index("Electronics"), html.index("Lenses"))
        self.assertIn('data-name="Lenses"', html)
        self.assertIn(f'data-parent_id="{self.category.pk}"', html)
        self.assertIn("1 product", html)

    def test_disabled_categories_are_marked(self):
        Category.objects.create(name="Old Stuff", is_active=False)
        self.assertIn("Disabled", self.html("/staff/categories/"))

    def test_brands_with_counts(self):
        brand = Brand.objects.create(name="Acme")
        Product.objects.create(
            seller=self.seller, category=self.category, brand=brand, name="Thing",
            description="x", product_type="physical",
        )
        html = self.html("/staff/brands/")
        self.assertIn("Acme", html)
        self.assertIn("1 product", html)


class PromotionPageTests(AdminCase):
    def window(self, start, end):
        now = timezone.now()
        return {"starts_at": now + timedelta(days=start), "ends_at": now + timedelta(days=end)}

    def status_of(self, html, marker):
        return html.split(marker)[1][:350]

    def test_coupon_statuses(self):
        Coupon.objects.create(code="LIVE", discount_type="fixed", discount_value=100, **self.window(-1, 5))
        Coupon.objects.create(code="OLD", discount_type="fixed", discount_value=100, **self.window(-9, -2))
        Coupon.objects.create(code="SOON", discount_type="fixed", discount_value=100, **self.window(2, 9))
        Coupon.objects.create(code="OFF", discount_type="fixed", discount_value=100, is_active=False, **self.window(-1, 5))
        html = self.html("/staff/coupons/")
        for code, status in [("LIVE", "Active"), ("OLD", "Expired"), ("SOON", "Upcoming"), ("OFF", "Disabled")]:
            self.assertIn(status, self.status_of(html, f"<strong>{code}</strong>"), code)

    def test_coupon_that_is_used_up(self):
        coupon = Coupon.objects.create(
            code="ONCE", discount_type="fixed", discount_value=100, usage_limit=1, **self.window(-1, 5)
        )
        from orders.services import create_order  # noqa: F401
        from promotions.models import PromotionRedemption
        PromotionRedemption.objects.create(
            coupon=coupon, user=self.buyer, order=self.make_order(), discount_amount=100
        )
        self.assertIn("Used up", self.status_of(self.html("/staff/coupons/"), "<strong>ONCE</strong>"))

    def test_promotion_statuses(self):
        Promotion.objects.create(title="Sale", created_by=self.boss, **self.window(-1, 5))
        Promotion.objects.create(title="Past", created_by=self.boss, **self.window(-9, -2))
        html = self.html("/staff/promotions/")
        self.assertIn("Active", html.split("Sale")[1][:300])
        self.assertIn("Expired", html.split("Past")[1][:300])


class LogPageTests(AdminCase):
    def test_newest_first_and_searchable(self):
        log_action(self.admin, "alpha_action", self.buyer, "Note a")
        log_action(self.admin, "beta_action", self.buyer, "Note b")
        html = self.html("/staff/logs/")
        self.assertLess(html.index("beta_action"), html.index("alpha_action"))
        filtered = self.html("/staff/logs/?q=alpha")
        self.assertIn("alpha_action", filtered)
        self.assertNotIn("beta_action", filtered)

    def test_pages_hold_fifty_entries(self):
        for number in range(55):
            log_action(self.admin, f"action_{number}", self.buyer, "")
        self.assertEqual(self.html("/staff/logs/").count('class="log-row"'), 50)
        self.assertEqual(self.html("/staff/logs/?page=2").count('class="log-row"'), 5)