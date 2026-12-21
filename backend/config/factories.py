from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import SellerProfile, User
from auctions.models import Auction
from catalog.models import Category, Product
from orders.services import create_order
from catalog.models import DigitalAsset, DigitalAssetVersion


class MarketplaceTestCase(TestCase):
    def setUp(self):
        self.admin = self.make_user("admin", is_staff=True)
        self.owner = self.make_user("owner")
        self.buyer = self.make_user("buyer")
        self.other = self.make_user("other")
        self.seller = SellerProfile.objects.create(user=self.owner, store_name="Shop", verification_status="approved")
        self.category = Category.objects.create(name="Electronics")

    def make_user(self, name, **extra):
        return User.objects.create_user(
            username=name, email=f"{name}@test.com", password="pass12345", **extra
        )

    def make_auction(self, name="Camera", category=None, product_type="physical",
                     brand=None, **extra):
        product = Product.objects.create(
            seller=self.seller, category=category or self.category, brand=brand,
            name=name, description="Test item", product_type=product_type,
        )
        now = timezone.now()
        data = {
            "status": "active", "starting_price": 1000, "minimum_increment": 100,
            "delivery_fee": 200, "start_at": now - timedelta(hours=1),
            "end_at": now + timedelta(hours=1),
        }
        data.update(extra)
        return Auction.objects.create(
            product=product, seller=self.seller, title=name, **data
        )

    def make_order(self, name="Camera"):
        auction = self.make_auction(name, status="sold", winner=self.buyer)
        return create_order(auction, 1000)

    def make_digital_order(self):
        product = Product.objects.create(
            seller=self.seller, category=self.category, name="Ebook",
            description="Test item", product_type="digital",
        )
        asset = DigitalAsset.objects.create(product=product, title="Book")
        version = DigitalAssetVersion.objects.bulk_create([
            DigitalAssetVersion(asset=asset, version_number=1, file="digital_assets/b.pdf")
        ])[0]
        asset.current_version = version
        asset.save()
        now = timezone.now()
        auction = Auction.objects.create(
            product=product, seller=self.seller, title="Ebook", status="sold",
            starting_price=1000, minimum_increment=100, winner=self.buyer,
            start_at=now - timedelta(days=2), end_at=now - timedelta(days=1),
        )
        return create_order(auction, 1000)