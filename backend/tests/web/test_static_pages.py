import re

from config.factories import MarketplaceTestCase

PAGES = ["/help/", "/auction-rules/", "/about/", "/contact/", "/terms/", "/privacy/"]


class StaticPageTests(MarketplaceTestCase):
    def html(self, url="/"):
        return self.client.get(url).content.decode()

    def hero(self):
        return self.html().split('class="hero"')[1].split("</section>")[0]

    def test_every_page_renders_with_its_heading(self):
        headings = {"/help/": "How can we help?", "/auction-rules/": "Auction rules",
                    "/about/": "premium auction house", "/contact/": "Get in touch",
                    "/terms/": "Terms of use", "/privacy/": "Privacy"}
        for url in PAGES:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertIn(headings[url], response.content.decode(), url)

    def test_every_footer_link_resolves(self):
        footer = self.html().split("<footer")[1]
        links = set(re.findall(r'href="(/[^"]*)"', footer))
        self.assertTrue({"/help/", "/about/", "/contact/", "/terms/", "/privacy/", "/auction-rules/"} <= links)
        for link in links:
            self.assertIn(self.client.get(link).status_code, (200, 302), link)

    def test_help_page_has_a_full_faq(self):
        html = self.html("/help/")
        self.assertGreaterEqual(html.count("<details>"), 12)
        self.assertIn("cannot be withdrawn", html)

    def test_rules_match_how_bidding_works(self):
        html = self.html("/auction-rules/")
        for phrase in ("reserve price", "cannot be withdrawn", "earlier one wins", "not an escrow"):
            self.assertIn(phrase, html)

    def test_guest_hero_offers_to_create_an_account(self):
        hero = self.hero()
        self.assertIn("Create an account", hero)
        self.assertIn("Live auctions every day", hero)

    def test_member_hero_offers_the_dashboard_instead(self):
        self.client.force_login(self.buyer)
        hero = self.hero()
        self.assertNotIn("Create an account", hero)
        self.assertIn('href="/buyer/"', hero)
        self.assertIn("Welcome back, buyer", hero)

    def test_sidebar_marks_the_current_page(self):
        html = self.html("/terms/")
        self.assertIn('class="is-active"', html.split('href="/terms/"')[1][:60])