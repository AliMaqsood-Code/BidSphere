from datetime import timedelta

from django.utils import timezone

from auctions.models import Collection
from catalog.models import Brand, Category
from communications.models import Review
from config.factories import MarketplaceTestCase


class MarketplacePageCase(MarketplaceTestCase):
    def html(self, url="/"):
        return self.client.get(url).content.decode()

    def section(self, html, section_id):
        return html.split(f'id="{section_id}"')[1].split("</section>")[0]


class HomeTests(MarketplacePageCase):
    def test_empty_site_hides_every_section(self):
        html = self.html()
        for name in ("ending-soon", "collections", "featured", "newly-listed",
                     "physical", "digital", "top-sellers"):
            self.assertNotIn(f'id="{name}"', html)

    def test_ending_soon_skips_expired_and_distant_auctions(self):
        now = timezone.now()
        self.make_auction("Soon Lamp")
        self.make_auction("Late Vase", end_at=now + timedelta(days=10))
        self.make_auction(
            "Gone Clock", start_at=now - timedelta(hours=3),
            end_at=now - timedelta(hours=1),
        )
        html = self.html()
        section = self.section(html, "ending-soon")
        self.assertIn("Soon Lamp", section)
        self.assertNotIn("Late Vase", section)
        self.assertNotIn("Gone Clock", html)

    def test_featured_auction_becomes_the_hero(self):
        self.make_auction("Hero Piece", is_featured=True)
        html = self.html()
        self.assertIn('class="float-card main"', html)
        self.assertIn("Hero Piece", html)
        self.assertNotIn('id="featured"', html)

    def test_physical_and_digital_sections_are_separate(self):
        self.make_auction("Phys Item")
        self.make_auction("Digi Item", product_type="digital", delivery_fee=0)
        html = self.html()
        physical = self.section(html, "physical")
        digital = self.section(html, "digital")
        self.assertIn("Phys Item", physical)
        self.assertNotIn("Digi Item", physical)
        self.assertIn("Digi Item", digital)

    def test_top_sellers_need_a_review(self):
        self.assertNotIn('id="top-sellers"', self.html())
        order = self.make_order()
        Review.objects.create(
            order=order, reviewer=self.buyer, seller=self.seller, rating=5
        )
        html = self.html()
        self.assertIn('id="top-sellers"', html)
        self.assertIn("Shop", self.section(html, "top-sellers"))

    def test_collection_needs_a_public_auction(self):
        collection = Collection.objects.create(title="Rare Finds")
        self.assertNotIn("Rare Finds", self.html())
        collection.auctions.add(self.make_auction("Hidden", status="draft"))
        self.assertNotIn("Rare Finds", self.html())
        collection.auctions.add(self.make_auction("Shown"))
        html = self.html()
        self.assertIn("Rare Finds", html)
        self.assertIn("/collections/rare-finds/", html)


class BrowseTests(MarketplacePageCase):
    def test_default_lists_only_live_auctions(self):
        now = timezone.now()
        self.make_auction("Live Chair")
        self.make_auction("Soon Chair", status="scheduled")
        self.make_auction("Draft Chair", status="draft")
        self.make_auction(
            "Gone Chair", start_at=now - timedelta(hours=3),
            end_at=now - timedelta(hours=1),
        )
        html = self.html("/auctions/")
        self.assertIn("Live Chair", html)
        for name in ("Soon Chair", "Draft Chair", "Gone Chair"):
            self.assertNotIn(name, html)

    def test_status_filters(self):
        self.make_auction("Soon Chair", status="scheduled")
        self.make_auction("Sold Chair", status="sold", winner=self.buyer)
        self.assertIn("Soon Chair", self.html("/auctions/?status=upcoming"))
        closed = self.html("/auctions/?status=closed")
        self.assertIn("Sold Chair", closed)
        self.assertNotIn("Soon Chair", closed)

    def test_text_search(self):
        self.make_auction("Brass Lamp")
        self.make_auction("Oak Chair")
        html = self.html("/auctions/?q=lamp")
        self.assertIn("Brass Lamp", html)
        self.assertNotIn("Oak Chair", html)

    def test_category_filter_includes_subcategories(self):
        lenses = Category.objects.create(name="Lenses", parent=self.category)
        other = Category.objects.create(name="Chairs")
        self.make_auction("Zoom Lens", category=lenses)
        self.make_auction("Oak Chair", category=other)
        html = self.html(f"/auctions/?category={self.category.pk}")
        self.assertIn("Zoom Lens", html)
        self.assertNotIn("Oak Chair", html)

    def test_brand_and_type_filters(self):
        brand = Brand.objects.create(name="Acme")
        self.make_auction("Branded Item", brand=brand)
        self.make_auction("Digital Item", product_type="digital", delivery_fee=0)
        by_brand = self.html(f"/auctions/?brand={brand.pk}")
        self.assertIn("Branded Item", by_brand)
        self.assertNotIn("Digital Item", by_brand)
        by_type = self.html("/auctions/?type=digital")
        self.assertIn("Digital Item", by_type)
        self.assertNotIn("Branded Item", by_type)

    def test_price_range(self):
        self.make_auction("Cheap Pen", starting_price=500)
        self.make_auction("Mid Pen", starting_price=3000)
        self.make_auction("Dear Pen", starting_price=9000)
        html = self.html("/auctions/?min=1000&max=5000")
        self.assertIn("Mid Pen", html)
        self.assertNotIn("Cheap Pen", html)
        self.assertNotIn("Dear Pen", html)

    def test_sorting_by_price(self):
        self.make_auction("Zebra Cheap", starting_price=1000)
        self.make_auction("Zebra Dear", starting_price=9000)
        low = self.html("/auctions/?sort=price_low")
        high = self.html("/auctions/?sort=price_high")
        self.assertLess(low.index("Zebra Cheap"), low.index("Zebra Dear"))
        self.assertLess(high.index("Zebra Dear"), high.index("Zebra Cheap"))

    def test_pagination_keeps_the_filters(self):
        for number in range(13):
            self.make_auction(f"Item {number}")
        first = self.html("/auctions/?q=Item")
        self.assertEqual(first.count('class="auction-card"'), 12)
        self.assertIn("page=2", first)
        self.assertIn("q=Item", first)
        second = self.html("/auctions/?q=Item&page=2")
        self.assertEqual(second.count('class="auction-card"'), 1)

    def test_bad_input_is_ignored(self):
        url = "/auctions/?min=abc&max=&category=xyz&sort=hack&status=nope&page=zzz&brand=-4"
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_page_has_filters_and_view_toggle(self):
        html = self.html("/auctions/")
        self.assertIn('id="filter-form"', html)
        self.assertIn('data-view-toggle="list"', html)
        self.assertIn("No auctions match", html)


class CollectionTests(MarketplacePageCase):
    def test_index_and_detail(self):
        collection = Collection.objects.create(title="Collector Picks")
        collection.auctions.add(self.make_auction("Brass Compass"))
        collection.auctions.add(self.make_auction("Draft Radio", status="draft"))
        self.assertIn("Collector Picks", self.html("/collections/"))
        detail = self.html("/collections/collector-picks/")
        self.assertIn("Brass Compass", detail)
        self.assertNotIn("Draft Radio", detail)

    def test_inactive_collection_is_not_found(self):
        Collection.objects.create(title="Hidden", is_active=False)
        self.assertEqual(self.client.get("/collections/hidden/").status_code, 404)

    def test_slugs_are_unique(self):
        first = Collection.objects.create(title="Same Title")
        second = Collection.objects.create(title="Same Title")
        self.assertNotEqual(first.slug, second.slug)