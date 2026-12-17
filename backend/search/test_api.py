from config.factories import MarketplaceTestCase


class SearchApiTests(MarketplaceTestCase):
    def create(self, **extra):
        self.client.force_login(self.buyer)
        return self.client.post(
            "/api/searches/", {"name": "Cameras", **extra},
            content_type="application/json",
        )

    def test_create_and_list(self):
        self.assertEqual(self.create().status_code, 201)
        results = self.client.get("/api/searches/").json()["results"]
        self.assertEqual(len(results), 1)

    def test_bad_price_range(self):
        response = self.create(minimum_price="500", maximum_price="100")
        self.assertEqual(response.status_code, 400)

    def test_cannot_delete_anothers_search(self):
        pk = self.create().json()["id"]
        self.client.force_login(self.other)
        self.assertEqual(self.client.delete(f"/api/searches/{pk}/").status_code, 404)