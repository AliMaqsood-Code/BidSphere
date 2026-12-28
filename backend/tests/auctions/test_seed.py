import io
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.apps import apps
from django.core.files.storage import FileSystemStorage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from accounts.models import SellerProfile, SellerVerificationDocument
from auctions.management.commands import seed_demo as seeder
from auctions.models import Auction
from catalog.models import Brand, DigitalAssetVersion, Product
from moderation.models import DisputeMessage
from orders.models import DigitalDeliveryAccess
from promotions.models import Promotion

APPS = ["accounts", "catalog", "auctions", "bidding", "orders",
        "communications", "promotions", "moderation", "search"]


def make_image(color, size, fmt):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, fmt)
    return buffer.getvalue()


class SeedCase(TestCase):
    def setUp(self):
        media, private = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.photos = Path(tempfile.mkdtemp())
        for folder in (media, private, self.photos):
            self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        self.enterContext(override_settings(MEDIA_ROOT=media))
        for model, field in ((DigitalAssetVersion, "file"),
                             (SellerVerificationDocument, "document_file"),
                             (DisputeMessage, "attachment")):
            self.enterContext(patch.object(
                model._meta.get_field(field), "storage", FileSystemStorage(location=private)))
        self.enterContext(patch.object(seeder, "SEED_MEDIA", self.photos))

    def seed(self):
        out = io.StringIO()
        call_command("seed_demo", stdout=out)
        return out.getvalue()


class SeedTests(SeedCase):
    def test_seed_covers_everything_with_twelve_auctions(self):
        self.seed()
        for label in APPS:
            for model in apps.get_app_config(label).get_models():
                self.assertGreater(model.objects.count(), 0, model.__name__)
        self.assertEqual(Auction.objects.count(), 12)
        self.assertEqual(set(Auction.objects.values_list("status", flat=True)), set(Auction.Status.values))
        self.assertTrue(DigitalDeliveryAccess.objects.filter(download_count=1).exists())

    def test_cannot_seed_twice(self):
        self.seed()
        with self.assertRaises(CommandError):
            self.seed()

    def test_local_photos_are_used_resized_and_reported(self):
        (self.photos / "iphone-1.jpg").write_bytes(make_image((10, 10, 200), (3000, 2000), "JPEG"))
        (self.photos / "iphone-2.png").write_bytes(make_image((10, 200, 10), (800, 600), "PNG"))
        (self.photos / "galaxy-1.jpg").write_bytes(b"not an image")
        output = self.seed()

        iphone = list(Product.objects.get(name="iPhone 13 128GB").images.order_by("display_order"))
        self.assertEqual([i.image.name for i in iphone], ["products/iphone-1.jpg", "products/iphone-2.jpg"])
        self.assertTrue(iphone[0].is_primary)
        self.assertLessEqual(iphone[0].image.width, 1200)
        galaxy = Product.objects.get(name="Samsung Galaxy S22").images.count()
        self.assertEqual(galaxy, 2)

        generated = [line for line in output.splitlines() if line.startswith("Generated pictures used for")][0]
        self.assertIn("galaxy", generated)
        self.assertNotIn("iphone", generated)
        self.assertIn("1 of 12", output)
        self.assertIn("galaxy-1.jpg", output)

    def test_logos_and_banners_are_generated(self):
        self.seed()
        self.assertFalse(SellerProfile.objects.filter(store_logo="").exists())
        self.assertFalse(Brand.objects.filter(logo="").exists())
        self.assertEqual(Promotion.objects.exclude(banner_image="").count(), Promotion.objects.count())
        self.assertIn("techhub-lahore-logo", SellerProfile.objects.get(store_name="TechHub Lahore").store_logo.name)


class ImageToolTests(SimpleTestCase):
    def test_lettermark_is_a_square_png(self):
        logo = seeder.Command().lettermark("Vintage Vault")
        self.assertEqual(logo.name, "vintage-vault-logo.png")
        self.assertEqual(Image.open(io.BytesIO(logo.read())).size, (400, 400))

    def test_banner_is_wide(self):
        banner = seeder.Command().banner("Free Delivery Weekend", "Selected sellers")
        self.assertEqual(Image.open(io.BytesIO(banner.read())).size, (1200, 400))