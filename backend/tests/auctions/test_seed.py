import shutil
import tempfile
from unittest.mock import patch

from django.apps import apps
from django.core.files.storage import FileSystemStorage
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from accounts.models import SellerVerificationDocument
from auctions.models import Auction
from catalog.models import DigitalAssetVersion
from moderation.models import DisputeMessage
from orders.models import DigitalDeliveryAccess

APPS = [
    "accounts", "catalog", "auctions", "bidding", "orders",
    "communications", "promotions", "moderation", "search",
]


class SeedTests(TestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        private = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        self.addCleanup(shutil.rmtree, private, ignore_errors=True)
        self.enterContext(override_settings(MEDIA_ROOT=media))
        for model, field in (
            (DigitalAssetVersion, "file"),
            (SellerVerificationDocument, "document_file"),
            (DisputeMessage, "attachment"),
        ):
            self.enterContext(patch.object(
                model._meta.get_field(field), "storage",
                FileSystemStorage(location=private),
            ))

    def seed(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))

    def test_seed_covers_everything(self):
        self.seed()
        for label in APPS:
            for model in apps.get_app_config(label).get_models():
                self.assertGreater(model.objects.count(), 0, model.__name__)
        statuses = set(Auction.objects.values_list("status", flat=True))
        self.assertEqual(statuses, set(Auction.Status.values))
        self.assertTrue(DigitalDeliveryAccess.objects.filter(download_count=1).exists())

    def test_cannot_seed_twice(self):
        self.seed()
        with self.assertRaises(CommandError):
            self.seed()