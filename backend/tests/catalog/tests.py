import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from accounts.models import SellerProfile
from config.factories import MarketplaceTestCase

GIF = (
    b"GIF87a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff,"
    b"\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
)


class CatalogApiTests(MarketplaceTestCase):
    url = "/api/catalog/products/"

    def create(self):
        return self.client.post(
            self.url,
            {
                "name": "Lens", "description": "Good", "product_type": "physical",
                "category_id": self.category.pk,
            },
            content_type="application/json",
        )

    def rename(self, pk):
        return self.client.patch(
            f"{self.url}{pk}/", {"name": "New"}, content_type="application/json"
        )

    def test_seller_can_create_product(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.create().status_code, 201)

    def test_non_seller_cannot_create_product(self):
        self.client.force_login(self.buyer)
        self.assertEqual(self.create().status_code, 403)

    def test_cannot_edit_another_sellers_product(self):
        self.client.force_login(self.owner)
        pk = self.create().json()["id"]
        SellerProfile.objects.create(user=self.other, store_name="Two")
        self.client.force_login(self.other)
        self.assertEqual(self.rename(pk).status_code, 404)

    def test_product_in_auction_is_locked(self):
        product = self.make_auction().product
        self.client.force_login(self.owner)
        self.assertEqual(self.rename(product.pk).status_code, 400)

    def test_image_upload_checks_content(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        self.client.force_login(self.owner)
        url = f"{self.url}{self.create().json()['id']}/images/"
        with override_settings(MEDIA_ROOT=folder):
            bad = SimpleUploadedFile("a.gif", b"not an image")
            self.assertEqual(self.client.post(url, {"image": bad}).status_code, 400)
            good = SimpleUploadedFile("b.gif", GIF)
            self.assertEqual(self.client.post(url, {"image": good}).status_code, 201)