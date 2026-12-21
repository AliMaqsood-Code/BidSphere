import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from catalog.models import Category, Product, ProductAttribute, ProductAttributeValue
from config.factories import MarketplaceTestCase
from tests.catalog.tests import GIF


class SellerCatalogApiTests(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)
        self.color = ProductAttribute.objects.create(name="Color", data_type="text")
        self.year = ProductAttribute.objects.create(
            category=self.category, name="Year", data_type="number", is_required=True
        )

    def create(self, attributes):
        return self.client.post(
            "/api/catalog/products/",
            {"name": "Lens", "description": "Good", "product_type": "physical",
             "category_id": self.category.pk, "attributes": attributes},
            content_type="application/json",
        )

    def test_attributes_are_saved(self):
        response = self.create({str(self.color.pk): "Maroon", str(self.year.pk): "2020"})
        self.assertEqual(response.status_code, 201)
        values = ProductAttributeValue.objects.values_list("attribute__name", "value")
        self.assertEqual(set(values), {("Color", "Maroon"), ("Year", "2020")})

    def test_required_attribute_is_enforced_and_rolls_back(self):
        response = self.create({str(self.color.pk): "Maroon"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Year", str(response.json()["error"]))
        self.assertEqual(Product.objects.count(), 0)

    def test_wrong_value_type_is_rejected(self):
        self.assertEqual(self.create({str(self.year.pk): "abc"}).status_code, 400)

    def test_attribute_from_another_category_is_rejected(self):
        other = ProductAttribute.objects.create(
            category=Category.objects.create(name="Other"), name="Size", data_type="text"
        )
        response = self.create({str(self.year.pk): "2020", str(other.pk): "L"})
        self.assertEqual(response.status_code, 400)

    def test_empty_optional_value_removes_it(self):
        pk = self.create({str(self.color.pk): "Maroon", str(self.year.pk): "2020"}).json()["id"]
        self.client.patch(
            f"/api/catalog/products/{pk}/", {"attributes": {str(self.color.pk): ""}},
            content_type="application/json",
        )
        self.assertFalse(ProductAttributeValue.objects.filter(attribute=self.color).exists())

    def test_deleting_the_main_photo_promotes_the_next(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        pk = self.create({str(self.year.pk): "2020"}).json()["id"]
        url = f"/api/catalog/products/{pk}/images/"
        with override_settings(MEDIA_ROOT=folder):
            for name in ("a.gif", "b.gif"):
                self.client.post(url, {"image": SimpleUploadedFile(name, GIF)})
            first, second = Product.objects.get(pk=pk).images.order_by("id")
            self.assertTrue(first.is_primary)
            self.client.delete(f"{url}{first.pk}/")
            second.refresh_from_db()
            self.assertTrue(second.is_primary)

    def test_set_primary_photo(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        pk = self.create({str(self.year.pk): "2020"}).json()["id"]
        url = f"/api/catalog/products/{pk}/images/"
        with override_settings(MEDIA_ROOT=folder):
            for name in ("a.gif", "b.gif"):
                self.client.post(url, {"image": SimpleUploadedFile(name, GIF)})
            first, second = Product.objects.get(pk=pk).images.order_by("id")
            self.client.post(f"{url}{second.pk}/primary/")
            first.refresh_from_db()
            second.refresh_from_db()
            self.assertEqual((first.is_primary, second.is_primary), (False, True))