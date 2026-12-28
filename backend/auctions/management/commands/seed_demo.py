import io
from datetime import timedelta
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw, ImageFont, ImageOps

from accounts.models import (
    Address, SellerProfile, SellerVerificationDocument, User, UserProfile,
)
from auctions import services as auctions_svc
from auctions.models import (
    Auction, AuctionAnswer, AuctionQuestion, AuctionReport, AuctionWatchlist, Collection,
)
from bidding import services as bids_svc
from bidding.models import BidderRestriction
from catalog.models import (
    Brand, Category, DigitalAsset, DigitalAssetVersion, Product, ProductAttribute,
    ProductAttributeValue, ProductImage,
)
from communications import services as comms
from communications.models import Conversation, NotificationPreference
from moderation import services as mod_svc
from orders import payments as pay
from orders.models import ReturnRequest, Shipment, ShipmentTrackingEvent
from orders.services import close_auction
from promotions.models import Coupon, Promotion
from promotions.services import apply_coupon
from search.models import SavedSearch

PASSWORD = "Demo@12345"
GUARD_EMAIL = "demo.moderator@bidsphere.test"
SEED_MEDIA = Path(settings.BASE_DIR) / "seed_media"
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
APPS = [
    "accounts", "catalog", "auctions", "bidding", "orders",
    "communications", "promotions", "moderation", "search",
]
COLORS = [(23, 105, 224), (22, 134, 91), (20, 38, 61), (91, 60, 196), (190, 24, 93), (8, 145, 178)]
PDF = b"%PDF-1.4\n% BidSphere demo file\n"
ZIP = b"PK\x05\x06" + b"\x00" * 18

SELLERS = [
    ("tech", "ali.khan", "Ali", "Khan", "Lahore", "TechHub Lahore",
     "Phones, laptops and cameras from trusted sources.", "approved"),
    ("vintage", "sara.ahmed", "Sara", "Ahmed", "Karachi", "Vintage Vault",
     "Watches, furniture and antiques with honest descriptions.", "approved"),
    ("digital", "bilal.designs", "Bilal", "Siddiqui", "Islamabad", "Digital Den",
     "Templates and software for creators.", "approved"),
    ("new", "hina.malik", "Hina", "Malik", "Lahore", "Hina's Boutique",
     "A new store waiting for approval.", "pending"),
    ("shady", "kamran.deals", "Kamran", "Butt", "Faisalabad", "Quick Deals PK",
     "Bulk deals on branded items.", "approved"),
]
BUYERS = [
    ("b1", "usman.tariq", "Usman", "Tariq", "Lahore"),
    ("b2", "ayesha.noor", "Ayesha", "Noor", "Karachi"),
    ("b3", "hassan.raza", "Hassan", "Raza", "Islamabad"),
    ("b4", "fatima.zahra", "Fatima", "Zahra", "Rawalpindi"),
]
CATEGORIES = [
    ("Electronics", None), ("Phones", "Electronics"), ("Laptops", "Electronics"),
    ("Cameras", "Electronics"), ("Watches", None), ("Furniture", None),
    ("Collectibles", None), ("Clothing", None), ("Digital Goods", None),
    ("Ebooks", "Digital Goods"), ("Software", "Digital Goods"),
    ("Design Templates", "Digital Goods"),
]
BRANDS = ["Apple", "Samsung", "Sony", "Canon", "Seiko", "Casio", "Dell"]
ATTRIBUTES = [
    (None, "Color", "text", False),
    ("Phones", "Storage", "text", True), ("Phones", "RAM (GB)", "number", False),
    ("Phones", "Dual SIM", "boolean", False),
    ("Laptops", "RAM (GB)", "number", False), ("Laptops", "Screen Size (inch)", "number", False),
    ("Cameras", "Megapixels", "number", False),
    ("Watches", "Water Resistant", "boolean", False), ("Watches", "Movement", "text", False),
    ("Watches", "Year", "number", False),
    ("Furniture", "Material", "text", False), ("Collectibles", "Year", "number", False),
    ("Ebooks", "Pages", "number", False), ("Ebooks", "Language", "text", False),
    ("Software", "License", "text", False), ("Design Templates", "File Format", "text", False),
]
PRODUCTS = [
    ("iphone", "tech", "Phones", "Apple", "iPhone 13 128GB",
     "Battery health 88 percent, PTA approved, with box.", "physical", "used",
     {"Storage": "128GB", "RAM (GB)": "4", "Dual SIM": "no", "Color": "Midnight"}),
    ("galaxy", "tech", "Phones", "Samsung", "Samsung Galaxy S22",
     "Excellent condition, official warranty remaining.", "physical", "used",
     {"Storage": "256GB", "RAM (GB)": "8", "Dual SIM": "yes", "Color": "Phantom Black"}),
    ("canon", "tech", "Cameras", "Canon", "Canon EOS 200D II",
     "Brand new, sealed box.", "physical", "new", {"Megapixels": "24.1"}),
    ("dell", "tech", "Laptops", "Dell", "Dell XPS 13 9310",
     "Core i7, 16GB RAM, 512GB SSD.", "physical", "used",
     {"RAM (GB)": "16", "Screen Size (inch)": "13.4"}),
    ("headset", "tech", "Electronics", None, "Wireless Gaming Headset",
     "Surround sound, 30 hour battery.", "physical", "new", {}),
    ("sofa", "vintage", "Furniture", None, "Leather Sofa 3-Seater",
     "Genuine leather, very comfortable.", "physical", "used",
     {"Material": "Leather", "Color": "Brown"}),
    ("gshock", "vintage", "Watches", "Casio", "Casio G-Shock GA-2100",
     "New with tags and original box.", "physical", "new",
     {"Water Resistant": "yes", "Movement": "Quartz", "Year": "2023", "Color": "Black"}),
    ("radio", "vintage", "Collectibles", None, "Vintage Tube Radio",
     "Powers on, restored cabinet.", "physical", "used", {"Year": "1955"}),
    ("handbag", "vintage", "Clothing", None, "Designer Handbag (Unverified)",
     "Looks like a designer piece, no receipt.", "physical", "used", {}),
    ("typewriter", "vintage", "Collectibles", None, "Old Typewriter",
     "Keys move freely, ribbon needs replacing.", "physical", "used", {"Year": "1948"}),
    ("presets", "digital", "Design Templates", None, "Photo Editing Presets Pack",
     "Fifty presets for portraits and landscapes.", "digital", "", {"File Format": "ZIP (XMP)"}),
    ("invoiceapp", "digital", "Software", None, "Invoice Manager Desktop App",
     "Create and track invoices offline.", "digital", "", {"License": "Single user"}),
]


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


class Command(BaseCommand):
    help = "Fill the database with demo data for every model."

    def handle(self, *args, **options):
        if User.objects.filter(email=GUARD_EMAIL).exists():
            raise CommandError(
                "Demo data already exists. To start over, delete db.sqlite3 and the media "
                "folder, run migrate, then run seed_demo again."
            )
        self.now = timezone.now()
        self.color = 0
        self.phone = 0
        self.with_photos, self.bad = [], []
        self.u, self.sp, self.cat, self.brand = {}, {}, {}, {}
        self.attr, self.p, self.a, self.o = {}, {}, {}, {}
        with transaction.atomic():
            self.make_users()
            self.make_catalog()
            self.make_promotions()
            self.make_searches()
            self.make_auctions()
            self.make_collections()
            self.make_social()
            self.make_moderation()
        self.summary()

    # ---------- generated pictures ----------

    def at(self, days):
        return self.now + timedelta(days=days)

    def png(self, picture, name):
        buffer = io.BytesIO()
        picture.save(buffer, "PNG")
        return ContentFile(buffer.getvalue(), name=name)

    def image(self, label):
        colour = COLORS[self.color % len(COLORS)]
        self.color += 1
        tint = tuple(min(255, c + 45) for c in colour)
        picture = Image.new("RGB", (800, 600), colour)
        draw = ImageDraw.Draw(picture)
        draw.ellipse((470, -140, 960, 350), fill=tint)
        draw.ellipse((-160, 330, 340, 780), fill=tint)
        draw.text((48, 500), label[:28], fill="white", font=font(40))
        return self.png(picture, f"{slugify(label)[:40] or 'image'}.png")

    def lettermark(self, text):
        initials = "".join(w[0] for w in text.replace("'", "").split()[:2]).upper() or "B"
        picture = Image.new("RGB", (400, 400), COLORS[sum(map(ord, text)) % len(COLORS)])
        draw = ImageDraw.Draw(picture)
        box = draw.textbbox((0, 0), initials, font=font(170))
        x = (400 - (box[2] - box[0])) / 2 - box[0]
        y = (400 - (box[3] - box[1])) / 2 - box[1]
        draw.text((x, y), initials, fill="white", font=font(170))
        return self.png(picture, f"{slugify(text)[:40]}-logo.png")

    def banner(self, title, subtitle=""):
        picture = Image.new("RGB", (1200, 400), (20, 38, 61))
        draw = ImageDraw.Draw(picture)
        draw.ellipse((820, -180, 1320, 320), fill=(23, 105, 224))
        draw.ellipse((-120, 250, 260, 630), fill=(22, 134, 91))
        draw.ellipse((980, 230, 1120, 370), fill=(95, 227, 176))
        draw.text((70, 130), title[:30], fill="white", font=font(56))
        if subtitle:
            draw.text((70, 225), subtitle[:60], fill=(190, 205, 225), font=font(30))
        return self.png(picture, f"{slugify(title)[:40]}-banner.png")

    def product_pictures(self, key, name):
        pictures = []
        for path in sorted(SEED_MEDIA.glob(f"{key}-*"))[:3]:
            if path.suffix.lower() not in PHOTO_TYPES:
                continue
            try:
                picture = Image.open(path)
                picture.load()
                picture = ImageOps.exif_transpose(picture).convert("RGB")
            except (OSError, ValueError):
                self.bad.append(path.name)
                continue
            picture.thumbnail((1200, 900))
            buffer = io.BytesIO()
            picture.save(buffer, "JPEG", quality=88)
            pictures.append(ContentFile(buffer.getvalue(), name=f"{key}-{len(pictures) + 1}.jpg"))
        if pictures:
            self.with_photos.append(key)
            return pictures
        return [self.image(f"{name} {n}") for n in (1, 2)]

    # ---------- helpers ----------

    def person(self, username, first, last, bio="", **extra):
        self.phone += 1
        user = User.objects.create_user(
            username=username, email=f"{username}@bidsphere.test", password=PASSWORD,
            first_name=first, last_name=last, phone_number=f"0300-{1000000 + self.phone}", **extra,
        )
        UserProfile.objects.create(
            user=user, bio=bio, preferred_contact_method="phone" if self.phone % 3 == 0 else "email",
        )
        return user

    def address(self, user, label, line, city, default=True):
        return Address.objects.create(
            user=user, label=label, recipient_name=user.get_full_name(),
            phone_number=user.phone_number, address_line_1=line, city=city,
            postal_code="54000", country="Pakistan", is_default=default,
        )

    def document(self, seller, kind, status, note=""):
        done = status != "pending"
        SellerVerificationDocument.objects.create(
            seller=seller, document_type=kind, status=status, admin_note=note,
            document_file=ContentFile(PDF, name=f"{slugify(kind)}.pdf"),
            reviewed_by=self.u["mod"] if done else None, reviewed_at=self.now if done else None,
        )

    def auction(self, key, title, start, step, begin=-3, end=1, reserve=None, fee=0, **extra):
        product = self.p[key]
        return Auction.objects.create(
            product=product, seller=product.seller, title=title,
            description=f"{product.name}. Ask the seller anything before you bid.",
            starting_price=start, minimum_increment=step, reserve_price=reserve,
            delivery_fee=fee, start_at=self.at(begin), end_at=self.at(end), **extra,
        )

    def live(self, auction):
        auction = auctions_svc.submit_for_approval(auction, auction.seller.user)
        auction = auctions_svc.approve(auction, self.u["mod"])
        mod_svc.log_action(self.u["mod"], "auction_approve", auction, "Approved listing")
        return auction

    def settle(self, auction):
        Auction.objects.filter(pk=auction.pk).update(end_at=self.now - timedelta(hours=1))
        return close_auction(auction.pk)

    def sell(self, key, title, start, step, bids, fee=0, reserve=None):
        auction = self.live(self.auction(key, title, start, step, fee=fee, reserve=reserve))
        for user, amount in bids:
            bids_svc.place_bid(auction, self.u[user], amount)
        self.a[key] = self.settle(auction)
        return self.a[key]

    def cod(self, order, buyer, seller, until):
        buyer, seller = self.u[buyer], self.u[seller]
        pay.choose_payment_method(order, buyer, "cash_on_delivery")
        pay.confirm_order(order, seller)
        pay.ship_order(order, seller, "TCS", f"TCS-{4000000 + order.pk}")
        shipment = Shipment.objects.get(order=order)
        shipment.status = "in_transit"
        shipment.save()
        ShipmentTrackingEvent.objects.create(
            shipment=shipment, status="in_transit", location="Lahore Sorting Centre",
            description="The parcel left the sorting centre.", event_at=self.now, created_by=seller,
        )
        if until == "shipped":
            return order
        pay.mark_delivered(order, seller)
        return order if until == "delivered" else pay.record_cash(order, seller, "Cash collected on delivery")

    # ---------- people and catalog ----------

    def make_users(self):
        boss = User.objects.create_superuser(
            username="demo.admin", email="demo.admin@bidsphere.test", password=PASSWORD,
            first_name="System", last_name="Admin",
        )
        UserProfile.objects.create(user=boss, bio="Platform administrator.")
        self.u["boss"] = boss
        self.u["mod"] = self.person(
            "demo.moderator", "Nadia", "Hussain", "Reviews listings, sellers and reports.", is_staff=True,
        )
        for key, username, first, last, city, store, text, status in SELLERS:
            user = self.person(username, first, last, f"Owner of {store}.")
            self.address(user, "Shop", "12 Main Boulevard", city)
            self.sp[key] = SellerProfile.objects.create(
                user=user, store_name=store, store_description=text,
                store_logo=self.lettermark(store), verification_status=status,
                verified_at=self.now if status == "approved" else None,
            )
            self.u[key] = user
        for key in ("tech", "vintage", "digital"):
            self.document(self.sp[key], "CNIC", "approved")
            self.document(self.sp[key], "Business registration", "approved")
            mod_svc.log_action(self.u["mod"], "seller_approve", self.sp[key], "Documents verified")
        self.document(self.sp["new"], "CNIC", "pending")
        self.document(self.sp["new"], "Utility bill", "pending")
        self.document(self.sp["shady"], "CNIC", "rejected", "The image is blurry.")
        for key, username, first, last, city in BUYERS:
            user = self.person(username, first, last, f"Collector based in {city}.")
            self.address(user, "Home", "House 5, Street 9", city)
            self.u[key] = user
        self.address(self.u["b1"], "Office", "Floor 3, Gulberg Plaza", "Lahore", False)
        self.u["rana"] = self.person("rana.spam", "Rana", "Spam", "Places many bids.")
        self.u["old"] = self.person("old.account", "Old", "Account", "Closed account.", is_active=False)
        NotificationPreference.objects.create(user=self.u["b1"], promotion_updates=False)
        NotificationPreference.objects.create(user=self.u["b2"])
        NotificationPreference.objects.create(user=self.u["b4"], message_updates=False)

    def make_catalog(self):
        for name, parent in CATEGORIES:
            self.cat[name] = Category.objects.create(
                name=name, parent=self.cat.get(parent), description=f"{name} listings.")
        Category.objects.create(name="Vehicles", description="Not open yet.", is_active=False)
        for name in BRANDS:
            self.brand[name] = Brand.objects.create(
                name=name, description=f"{name} products.", logo=self.lettermark(name))
        for cat, name, kind, required in ATTRIBUTES:
            self.attr[(cat, name)] = ProductAttribute.objects.create(
                category=self.cat.get(cat), name=name, data_type=kind, is_required=required)
        for key, seller, cat, brand, name, text, kind, cond, attrs in PRODUCTS:
            product = Product.objects.create(
                seller=self.sp[seller], category=self.cat[cat], brand=self.brand.get(brand),
                name=name, description=text, product_type=kind, condition=cond)
            for number, content in enumerate(self.product_pictures(key, name)):
                ProductImage.objects.create(
                    product=product, image=content, alt_text=f"{name}, photo {number + 1}",
                    is_primary=number == 0, display_order=number)
            for attribute, value in attrs.items():
                ProductAttributeValue.objects.create(
                    product=product, value=value,
                    attribute=self.attr.get((cat, attribute)) or self.attr[(None, attribute)])
            self.p[key] = product
        self.asset("presets", "Presets Pack", [
            ("presets-v1.zip", "Initial release."), ("presets-v2.zip", "Added 10 portrait presets.")])
        self.asset("invoiceapp", "Invoice Manager", [("invoice-app.zip", "Version 1.0.")])

    def asset(self, key, title, versions):
        asset = DigitalAsset.objects.create(
            product=self.p[key], title=title, description=f"Download of {title}.")
        for number, (filename, notes) in enumerate(versions, start=1):
            version = DigitalAssetVersion.objects.create(
                asset=asset, version_number=number, change_notes=notes,
                file=ContentFile(ZIP, name=filename))
        asset.current_version = version
        asset.save()

    def make_promotions(self):
        coupons = [
            ("WELCOME10", "percentage", 10, 1000, 1000, 100, 1, -30, 60),
            ("FLAT500", "fixed", 500, 5000, None, 50, 1, -10, 30),
            ("EXPIRED20", "percentage", 20, 0, None, None, 1, -60, -1),
            ("BIGSPENDER", "fixed", 5000, 100000, None, None, 2, -5, 90),
        ]
        for code, kind, value, minimum, cap, limit, per_user, start, end in coupons:
            Coupon.objects.create(
                code=code, discount_type=kind, discount_value=value, minimum_order_amount=minimum,
                maximum_discount=cap, usage_limit=limit, per_user_limit=per_user,
                starts_at=self.at(start), ends_at=self.at(end))
        campaigns = [
            ("New Year Mega Auction Sale", "Hundreds of listings from trusted sellers.", -5, 25),
            ("Free Delivery Weekend", "Selected sellers cover the delivery fee.", -1, 3),
            ("Eid Collection (ended)", "Last season's campaign.", -60, -30),
            ("Spring Electronics Fair", "Starts next month.", 30, 45),
        ]
        for title, text, start, end in campaigns:
            Promotion.objects.create(
                title=title, description=text, starts_at=self.at(start), ends_at=self.at(end),
                created_by=self.u["boss"], banner_image=self.banner(title, text))

    def make_searches(self):
        searches = [
            ("b1", "iPhone under 80k", {"query_text": "iphone", "maximum_price": 80000}, True),
            ("b2", "Phones", {"category": self.cat["Phones"]}, True),
            ("b3", "Digital downloads", {"product_type": "digital"}, True),
            ("b4", "Leather sofas", {"query_text": "sofa"}, True),
        ]
        for user, name, fields, alerts in searches:
            SavedSearch.objects.create(user=self.u[user], name=name, is_alert_enabled=alerts, **fields)

    # ---------- the 12 auctions ----------

    def make_auctions(self):
        u, a, o = self.u, self.a, self.o
        place, auto = bids_svc.place_bid, bids_svc.set_auto_bid

        a["iphone"] = self.live(self.auction(
            "iphone", "iPhone 13 128GB - PTA Approved", 60000, 1000, reserve=70000, fee=500))
        place(a["iphone"], u["b1"], 60000)
        place(a["iphone"], u["b2"], 62000)
        place(a["iphone"], u["b3"], 65000)
        auto(a["iphone"], u["b2"], 72000)
        place(a["iphone"], u["b1"], 68000)
        auto(a["iphone"], u["b3"], 75000)
        for buyer in ("b1", "b4"):
            AuctionWatchlist.objects.get_or_create(user=u[buyer], auction=a["iphone"])
        answered = AuctionQuestion.objects.create(
            auction=a["iphone"], asked_by=u["b2"], question_text="Does it include the original box?")
        AuctionAnswer.objects.create(
            question=answered, answered_by=u["tech"], answer_text="Yes, the box and charger are included.")
        AuctionQuestion.objects.create(
            auction=a["iphone"], asked_by=u["b3"], question_text="Can you meet in Islamabad?")

        a["galaxy"] = self.live(self.auction(
            "galaxy", "Samsung Galaxy S22 256GB", 40000, 500, begin=-1, end=90 / 1440, fee=400,
            extension_enabled=True, extension_window_seconds=7200,
            extension_seconds=600, max_extensions=3))
        place(a["galaxy"], u["b4"], 40000)
        place(a["galaxy"], u["b2"], 40500)
        place(a["galaxy"], u["b4"], 41000)

        a["canon"] = self.live(self.auction(
            "canon", "Canon EOS 200D II - Sealed", 30000, 500, begin=1, end=4, fee=500))

        self.sell("sofa", "Leather Sofa 3-Seater", 40000, 2000,
                  [("b4", 40000), ("b2", 42000)], fee=1500)
        o["sofa"] = a["sofa"].order
        self.cod(o["sofa"], "b2", "vintage", "delivered")
        dispute = mod_svc.open_dispute(
            o["sofa"], u["b2"], "damaged", "The left armrest has a deep scratch.")
        mod_svc.add_dispute_message(
            dispute, u["b2"], "Here is a photo of the damage.",
            ContentFile(self.image("Damage photo").read(), name="damage.png"))
        mod_svc.add_dispute_message(dispute, u["vintage"], "I will check my pictures and reply today.")
        dispute.status = "under_review"
        dispute.assigned_to = u["mod"]
        dispute.save()

        self.sell("gshock", "Casio G-Shock GA-2100", 12000, 500,
                  [("b3", 12000), ("b1", 12500)], fee=250)
        o["gshock"] = a["gshock"].order
        apply_coupon(o["gshock"], u["b1"], "WELCOME10")
        pay.choose_payment_method(o["gshock"], u["b1"], "cash_collection")
        pay.confirm_order(o["gshock"], u["vintage"])
        pay.mark_delivered(o["gshock"], u["vintage"])
        done = pay.record_cash(o["gshock"], u["vintage"], "Cash received at handover")
        review = comms.create_review(done, u["b1"], 4, "Nice watch, but the strap was scratched.")
        comms.respond_to_review(review, u["vintage"], "Sorry about that. You can return it.")
        ReturnRequest.objects.create(
            order=done, requested_by=u["b1"], reason="not_as_described",
            description="The strap has scratches that were not in the photos.")

        self.sell("presets", "Photo Editing Presets Pack", 1500, 100, [("b3", 1500), ("b4", 1600)])
        o["presets"] = a["presets"].order
        pay.choose_payment_method(o["presets"], u["b4"], "in_person_cash")
        pay.record_cash(o["presets"], u["digital"], "Cash received in person")
        access = u["b4"].digital_accesses.get()
        pay.download_file(access.access_token, u["b4"])

        self.sell("dell", "Dell XPS 13 9310", 70000, 1000,
                  [("b3", 70000), ("b1", 72000)], reserve=85000)

        a["headset"] = self.auction("headset", "Wireless Gaming Headset", 8000, 250, begin=2, end=5)
        a["radio"] = auctions_svc.submit_for_approval(
            self.auction("radio", "Vintage Tube Radio", 12000, 500, begin=1, end=6), u["vintage"])
        rejected = auctions_svc.submit_for_approval(
            self.auction("handbag", "Designer Handbag", 20000, 1000, begin=1, end=6), u["vintage"])
        a["handbag"] = auctions_svc.reject(
            rejected, u["mod"], "We cannot verify authenticity. Please add receipts.")
        mod_svc.log_action(u["mod"], "auction_reject", a["handbag"], "Authenticity")

        typewriter = self.live(self.auction("typewriter", "Old Typewriter", 7000, 250))
        for buyer in ("b2", "b3"):
            AuctionWatchlist.objects.get_or_create(user=u[buyer], auction=typewriter)
        a["typewriter"] = auctions_svc.change_status(
            typewriter, "cancelled", u["mod"], "Item damaged in storage")

        invoice_app = self.live(self.auction(
            "invoiceapp", "Invoice Manager Desktop App", 3000, 250, begin=-2, end=1))
        place(invoice_app, u["b2"], 3000)
        Auction.objects.filter(pk=invoice_app.pk).update(end_at=self.now - timedelta(hours=1))
        a["invoiceapp"] = auctions_svc.change_status(invoice_app, "ended", reason="End time reached")

        self.sp["shady"].is_suspended = True
        self.sp["shady"].verification_status = "rejected"
        self.sp["shady"].save()

    def make_collections(self):
        a = self.a
        Auction.objects.filter(pk__in=[a["iphone"].pk, a["galaxy"].pk]).update(is_featured=True)
        sets = [
            ("Collector's Picks", "Hand-picked finds with history and character.", ["sofa", "gshock", "dell"]),
            ("Ending This Week", "Last chance to place a bid.", ["galaxy", "iphone", "canon"]),
            ("Digital Downloads", "Templates and tools, delivered instantly.", ["presets", "invoiceapp"]),
        ]
        for order, (title, text, keys) in enumerate(sets):
            collection = Collection.objects.create(title=title, description=text, display_order=order)
            collection.auctions.set([a[k] for k in keys])

    def make_social(self):
        u = self.u
        chat = Conversation.objects.create(subject=self.a["iphone"].title, auction=self.a["iphone"])
        chat.participants.add(u["b2"], u["tech"])
        comms.send_message(chat, u["b2"], "Hi, is the battery original?")
        comms.send_message(chat, u["tech"], "Yes, it has never been replaced.")
        comms.read_messages(chat, u["b2"])
        comms.send_message(chat, u["b2"], "Great, thank you!")
        talk = Conversation.objects.create(subject=self.o["sofa"].order_number, order=self.o["sofa"])
        talk.participants.add(u["b2"], u["vintage"])
        comms.send_message(talk, u["vintage"], "Your sofa was delivered today.")
        comms.send_message(talk, u["b2"], "Thanks, I am checking it now.")

    def make_moderation(self):
        u = self.u
        BidderRestriction.objects.create(
            user=u["rana"], reason="Repeated fake bids.", restricted_by=u["mod"])
        handled = mod_svc.report_user(u["b1"], u["rana"], "spam", "Placed bids and never paid.")
        mod_svc.review_user_report(handled, u["mod"], "action_taken")
        mod_svc.report_user(u["b3"], u["rana"], "harassment", "Sent rude messages.")
        AuctionReport.objects.create(
            auction=self.a["iphone"], reported_by=u["b4"], reason="misleading_photos",
            details="The photos look like stock images.")
        mod_svc.log_action(u["boss"], "create_coupon", Coupon.objects.get(code="WELCOME10"), "")

    # ---------- report ----------

    def summary(self):
        missing, total = [], 0
        self.stdout.write(self.style.MIGRATE_HEADING("Rows created per model"))
        for label in APPS:
            for model in apps.get_app_config(label).get_models():
                count = model.objects.count()
                total += count
                if not count:
                    missing.append(f"{label}.{model.__name__}")
                self.stdout.write(f"  {label}.{model.__name__}: {count}")
        self.stdout.write(self.style.SUCCESS(f"\n{total} rows in total."))
        if missing:
            self.stdout.write(self.style.WARNING("Empty: " + ", ".join(missing)))
        generated = [p[0] for p in PRODUCTS if p[0] not in self.with_photos]
        self.stdout.write(f"\nProduct photos: your photos on {len(self.with_photos)} of {len(PRODUCTS)} products ({SEED_MEDIA}).")
        if generated:
            self.stdout.write(self.style.WARNING("Generated pictures used for: " + ", ".join(generated)))
        if self.bad:
            self.stdout.write(self.style.WARNING("Could not read: " + ", ".join(self.bad)))
        self.stdout.write(f"\nPassword for every demo account: {PASSWORD}")
        self.stdout.write("  Administrator: demo.admin@bidsphere.test")
        self.stdout.write("  Moderator:     demo.moderator@bidsphere.test")
        self.stdout.write("  Sellers:       ali.khan@bidsphere.test, sara.ahmed@bidsphere.test, bilal.designs@bidsphere.test")
        self.stdout.write("  Buyers:        usman.tariq@bidsphere.test, ayesha.noor@bidsphere.test (and 2 more)")