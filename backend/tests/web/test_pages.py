from django.contrib.auth.models import AnonymousUser

from catalog.models import Category
from config.factories import MarketplaceTestCase
from web.cards import card_data, card_queryset, watching_ids
from web.templatetags.ui import pkr, status_label


class PageTests(MarketplaceTestCase):
    def html(self, url="/"):
        return self.client.get(url).content.decode()

    def test_public_pages_render(self):
        for url in ["/", "/login/", "/register/", "/styleguide/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_visitor_sees_login_not_logout(self):
        html = self.html()
        self.assertIn("Log in", html)
        self.assertNotIn("Log out", html)

    def test_member_menu(self):
        self.client.force_login(self.buyer)
        html = self.html()
        self.assertIn("Log out", html)
        self.assertIn('href="/buyer/"', html)
        self.assertNotIn('href="/seller/"', html)
        self.assertNotIn('href="/staff/"', html)

    def test_seller_and_staff_links(self):
        self.client.force_login(self.owner)
        self.assertIn('href="/seller/"', self.html())
        self.client.force_login(self.admin)
        self.assertIn('href="/staff/"', self.html())

    def test_unsafe_next_is_ignored(self):
        self.assertIn('data-next="/"', self.html("/login/?next=https://evil.example/"))
        self.assertIn('data-next="/auctions/"', self.html("/login/?next=/auctions/"))

    def test_signed_in_user_skips_login_page(self):
        self.client.force_login(self.buyer)
        response = self.client.get("/login/?next=/auctions/")
        self.assertRedirects(response, "/auctions/", fetch_redirect_response=False)

    def test_category_row_lists_active_top_level_only(self):
        Category.objects.create(name="HiddenCategory", is_active=False)
        Category.objects.create(name="SubCategory", parent=self.category)
        html = self.html()
        self.assertIn(f"/auctions/?category={self.category.pk}", html)
        self.assertNotIn("HiddenCategory", html)
        self.assertNotIn("SubCategory", html)

    def test_pkr_format(self):
        self.assertEqual(pkr(125000), "Rs. 125,000")
        self.assertEqual(pkr("1500.5"), "Rs. 1,500.50")
        self.assertEqual(pkr(None), "")

    def test_status_labels(self):
        self.assertEqual(status_label("active"), "Live")
        self.assertEqual(status_label("mystery"), "Mystery")

    def test_card_data(self):
        auction = self.make_auction()
        self.buyer.watchlist.create(auction=auction)
        loaded = card_queryset().get(pk=auction.pk)
        card = card_data(loaded, watching_ids(self.buyer))
        self.assertTrue(card["watching"])
        self.assertEqual(card["price"], 1000)
        self.assertEqual(card["category"], "Electronics")
        self.assertEqual(card["bid_count"], 0)
        self.assertEqual(watching_ids(AnonymousUser()), set())

    def test_home_shows_category_tiles(self):
        html = self.html()
        self.assertIn("cat-tile", html)
        self.assertIn(f"/auctions/?category={self.category.pk}", html)

    def test_home_hides_tiles_without_categories(self):
        Category.objects.all().delete()
        self.assertNotIn("cat-tile", self.html())

    def test_category_icons(self):
        from web.templatetags.ui import category_icon
        self.assertEqual(category_icon("Watches"), "smartwatch")
        self.assertEqual(category_icon("Something else"), "grid")

    def test_auth_pages_fill_the_page(self):
        for url in ["/login/", "/register/"]:
            self.assertIn('class="page-auth"', self.html(url))
        self.assertNotIn("page-auth", self.html("/"))

    def test_ago_and_stars_filters(self):
        from datetime import timedelta

        from django.utils import timezone

        from web.templatetags.ui import ago, stars
        self.assertEqual(ago(timezone.now() - timedelta(minutes=5, seconds=3)), "5 min ago")
        self.assertEqual(ago(timezone.now()), "just now")
        self.assertEqual(str(stars(4)).count("bi-star-fill"), 4)