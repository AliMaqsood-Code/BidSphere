# BidSphere – Database Schema

This document defines the proposed relational database design for BidSphere, an online auction and bidding platform built with Django and SQLite.

It is the implementation-oriented companion to `README.md`. It lists the 50 planned application-owned models, their key fields, relationships, constraints, and important design decisions.

> **Implementation note:** Field names and types are a practical starting specification. They can be refined during development, but the design should retain at least 50 meaningful application-owned models. Django's built-in authentication, permission, session, and migration tables are additional and are not included in this count.

## 1. Conventions

- Primary keys: Django `BigAutoField` unless a model uses a deliberate UUID/token field for public access.
- Timestamps: `created_at` and/or `updated_at` where useful.
- Money: use `DecimalField`, never floating-point fields. For this project, currency is assumed to be PKR.
- Statuses: use Django `TextChoices` enums.
- Relationships: use explicit `ForeignKey`, `OneToOneField`, and `ManyToManyField` relationships.
- Deletion behavior: use `PROTECT` for important financial and auction history; use `CASCADE` for dependent records where deleting the parent should remove them; use `SET_NULL` for optional historical references.
- File uploads: validate extension, content type, and size. Store digital assets in a private/non-public location or protect their download view.
- All timestamps should be timezone-aware using Django's timezone support.
- Use `settings.AUTH_USER_MODEL` for user relationships.
- The custom `User` model must be configured in `AUTH_USER_MODEL` before the first migration.

## 2. Application and Model Count

| Django app | Models | Count |
|---|---|---:|
| `accounts` | User, UserProfile, Address, SellerProfile, SellerVerificationDocument | 5 |
| `catalog` | Category, Brand, Product, ProductImage, ProductAttribute, ProductAttributeValue, DigitalAsset, DigitalAssetVersion | 8 |
| `auctions` | Auction, AuctionStatusHistory, AuctionExtension, AuctionWatchlist, AuctionQuestion, AuctionAnswer, AuctionReport | 7 |
| `bidding` | Bid, AutoBid, AutoBidExecution, BidderRestriction | 4 |
| `orders` | Order, OrderItem, Payment, CashPaymentConfirmation, PaymentStatusHistory, Shipment, ShipmentTrackingEvent, DeliveryAddressSnapshot, Invoice, ReturnRequest, DigitalDeliveryAccess | 11 |
| `communications` | Conversation, Message, Notification, NotificationPreference, Review, ReviewResponse | 6 |
| `promotions` | Coupon, Promotion, PromotionRedemption | 3 |
| `moderation` | Dispute, DisputeMessage, UserReport, AdminActionLog | 4 |
| `search` | SavedSearch, SearchAlert | 2 |
| **Total** | | **50** |

The `search` app is part of the project structure and must be included in installed apps.

---

# 3. Accounts App

## 3.1 User

**Purpose:** Main authentication identity. Use a custom user model extending `AbstractUser`.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `username` | CharField(150) | Unique |
| `email` | EmailField | Unique; login identity; normalize on save/validation |
| `first_name` | CharField(150) | Optional |
| `last_name` | CharField(150) | Optional |
| `phone_number` | CharField(20) | Optional |
| `is_active` | BooleanField | Django account status |
| `is_staff` | BooleanField | Django admin access flag |
| `is_superuser` | BooleanField | Django permission flag |
| `date_joined` | DateTimeField | Django field |
| `last_login` | DateTimeField | Django field |

**Relationships:** One-to-one with `UserProfile`; optional one-to-one with `SellerProfile`; one-to-many with addresses, products, bids, orders, messages, notifications, and other user-owned records.

**Rules:** Set `USERNAME_FIELD = "email"` and `REQUIRED_FIELDS = ["username"]`. Use Django's password handling. Do not store raw passwords. Keep Django staff/superuser permissions separate from the application's buyer/seller capabilities.

## 3.2 UserProfile

**Purpose:** Additional user-facing profile information.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | OneToOneField(User) | Required, CASCADE |
| `profile_image` | ImageField | Optional |
| `bio` | TextField | Blank allowed |
| `date_of_birth` | DateField | Optional; collect only if needed |
| `preferred_contact_method` | CharField(20) | Optional choice |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Constraints:** One profile per user.

## 3.3 Address

**Purpose:** User shipping or collection address.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | ForeignKey(User) | Required, CASCADE |
| `label` | CharField(50) | e.g. Home, Office |
| `recipient_name` | CharField(150) | Required |
| `phone_number` | CharField(20) | Required |
| `address_line_1` | CharField(255) | Required |
| `address_line_2` | CharField(255) | Optional |
| `city` | CharField(100) | Required |
| `state_or_region` | CharField(100) | Optional |
| `postal_code` | CharField(20) | Optional |
| `country` | CharField(100) | Required |
| `is_default` | BooleanField | Default false |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Relationships:** Many addresses belong to one user.

**Rules:** Enforce at most one default address per user in application logic or with a conditional unique constraint where supported.

## 3.4 SellerProfile

**Purpose:** Seller-specific information for a user who wants to list products.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | OneToOneField(User) | Required, CASCADE |
| `store_name` | CharField(150) | Required, unique |
| `store_description` | TextField | Blank allowed |
| `store_logo` | ImageField | Optional |
| `verification_status` | CharField(20) | pending, approved, rejected |
| `is_suspended` | BooleanField | Default false |
| `verified_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Relationships:** One seller profile belongs to one user; one seller can own many products and auctions.

## 3.5 SellerVerificationDocument

**Purpose:** Documents submitted to support seller verification.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `seller` | ForeignKey(SellerProfile) | Required, CASCADE |
| `document_type` | CharField(50) | e.g. identity, business |
| `document_file` | FileField | Private storage |
| `status` | CharField(20) | pending, approved, rejected |
| `admin_note` | TextField | Blank allowed |
| `reviewed_by` | ForeignKey(User) | Nullable, SET_NULL |
| `reviewed_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Restrict document access to the owner and authorized administrators.

---

# 4. Catalog App

## 4.1 Category

**Purpose:** Hierarchical product categories.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `name` | CharField(100) | Required |
| `slug` | SlugField | Unique |
| `description` | TextField | Blank allowed |
| `parent` | ForeignKey(Category) | Nullable, SET_NULL; self-reference |
| `is_active` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |

**Relationships:** A category can have child categories and many products.

## 4.2 Brand

**Purpose:** Optional product brand.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `name` | CharField(120) | Unique |
| `slug` | SlugField | Unique |
| `description` | TextField | Blank allowed |
| `logo` | ImageField | Optional |
| `is_active` | BooleanField | Default true |

## 4.3 Product

**Purpose:** Seller-owned product record that can be listed in one or more auctions over time.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `seller` | ForeignKey(SellerProfile) | Required, PROTECT |
| `category` | ForeignKey(Category) | Required, PROTECT |
| `brand` | ForeignKey(Brand) | Nullable, SET_NULL |
| `name` | CharField(200) | Required |
| `slug` | SlugField | Unique |
| `description` | TextField | Required |
| `product_type` | CharField(20) | physical or digital |
| `condition` | CharField(30) | Optional; e.g. new, used |
| `stock_quantity` | PositiveIntegerField | Default 1 |
| `is_active` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Relationships:** Product belongs to a seller, category, and optional brand. It has many images, attribute values, digital assets, and auctions.

**Rules:** Validate that digital products have appropriate digital assets. Prevent a product from having more than one active auction at a time.

## 4.4 ProductImage

**Purpose:** Images belonging to a product.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `product` | ForeignKey(Product) | Required, CASCADE |
| `image` | ImageField | Required |
| `alt_text` | CharField(200) | Blank allowed |
| `is_primary` | BooleanField | Default false |
| `display_order` | PositiveIntegerField | Default 0 |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Enforce one primary image per product in application logic or with a conditional unique constraint.

## 4.5 ProductAttribute

**Purpose:** Defines reusable attributes for products, optionally scoped to a category.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `category` | ForeignKey(Category) | Nullable, CASCADE |
| `name` | CharField(100) | Required |
| `data_type` | CharField(20) | text, number, boolean, date |
| `is_required` | BooleanField | Default false |

**Constraints:** Consider unique `(category, name)`.

## 4.6 ProductAttributeValue

**Purpose:** Stores a product's value for a defined attribute.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `product` | ForeignKey(Product) | Required, CASCADE |
| `attribute` | ForeignKey(ProductAttribute) | Required, PROTECT |
| `value` | TextField | Store normalized display value |
| `created_at` | DateTimeField | Auto-created |

**Constraints:** Unique `(product, attribute)`.

## 4.7 DigitalAsset

**Purpose:** Digital file attached to a digital product.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `product` | ForeignKey(Product) | Required, CASCADE |
| `title` | CharField(200) | Required |
| `description` | TextField | Blank allowed |
| `current_version` | ForeignKey(DigitalAssetVersion) | Nullable; add after model declaration or use string reference |
| `is_active` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |

**Relationships:** A digital asset has multiple versions. The current version points to one of its versions.

## 4.8 DigitalAssetVersion

**Purpose:** Versioned private file for a digital asset.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `asset` | ForeignKey(DigitalAsset) | Required, CASCADE |
| `version_number` | PositiveIntegerField | Required |
| `file` | FileField | Private storage |
| `file_size` | PositiveBigIntegerField | Optional |
| `checksum` | CharField(128) | Optional |
| `change_notes` | TextField | Blank allowed |
| `uploaded_at` | DateTimeField | Auto-created |

**Constraints:** Unique `(asset, version_number)`.

**Implementation note:** The `DigitalAsset.current_version` relation is circular. Use a string model reference and validate that the selected version belongs to the same asset.

---

# 5. Auctions App

## 5.1 Auction

**Purpose:** Time-limited sale event for a product.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `product` | ForeignKey(Product) | Required, PROTECT |
| `seller` | ForeignKey(SellerProfile) | Required, PROTECT |
| `title` | CharField(200) | Required |
| `description` | TextField | Optional auction-specific details |
| `starting_price` | DecimalField(12,2) | Required |
| `current_price` | DecimalField(12,2) | Initially starting price |
| `minimum_increment` | DecimalField(12,2) | Must be greater than zero |
| `reserve_price` | DecimalField(12,2) | Nullable |
| `delivery_fee` | DecimalField(12,2) | Default 0; set by seller; 0 for digital products |
| `extension_enabled` | BooleanField | Default false |
| `extension_window_seconds` | PositiveIntegerField | Default 0; a bid this close to `end_at` triggers an extension |
| `extension_seconds` | PositiveIntegerField | Default 0; time added per extension |
| `max_extensions` | PositiveIntegerField | Default 0; upper limit on extensions |
| `start_at` | DateTimeField | Required |
| `end_at` | DateTimeField | Required |
| `status` | CharField(20) | draft, pending, rejected, scheduled, active, ended, sold, unsold, cancelled |
| `approved_by` | ForeignKey(User) | Nullable, SET_NULL |
| `approved_at` | DateTimeField | Nullable |
| `winner` | ForeignKey(User) | Nullable, SET_NULL |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Relationships:** An auction belongs to a product and seller; it has bids, status history, extensions, watchlist entries, questions, and reports.

**Rules:** `end_at` must be after `start_at`; prices must be non-negative; seller must own the product; product must not have another active auction. A sold auction must have a winner and a corresponding order. Enforce these rules in services and, where practical, database constraints.

## 5.2 AuctionStatusHistory

**Purpose:** Audit trail of auction status changes.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auction` | ForeignKey(Auction) | Required, CASCADE |
| `old_status` | CharField(20) | Nullable for initial status |
| `new_status` | CharField(20) | Required |
| `changed_by` | ForeignKey(User) | Nullable, SET_NULL |
| `reason` | TextField | Blank allowed |
| `created_at` | DateTimeField | Auto-created |

## 5.3 AuctionExtension

**Purpose:** Records an extension applied to an auction when configured anti-sniping rules are triggered.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auction` | ForeignKey(Auction) | Required, CASCADE |
| `triggered_by_bid` | ForeignKey(Bid) | Nullable, SET_NULL |
| `previous_end_at` | DateTimeField | Required |
| `new_end_at` | DateTimeField | Required |
| `extension_seconds` | PositiveIntegerField | Required |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Apply only when `Auction.extension_enabled` is true and the bid falls within `extension_window_seconds` of `end_at`. Never exceed `max_extensions`.

## 5.4 AuctionWatchlist

**Purpose:** Many-to-many relationship between users and watched auctions.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | ForeignKey(User) | Required, CASCADE |
| `auction` | ForeignKey(Auction) | Required, CASCADE |
| `created_at` | DateTimeField | Auto-created |

**Constraints:** Unique `(user, auction)`.

## 5.5 AuctionQuestion

**Purpose:** Buyer question on an auction.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auction` | ForeignKey(Auction) | Required, CASCADE |
| `asked_by` | ForeignKey(User) | Required, PROTECT |
| `question_text` | TextField | Required |
| `is_visible` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |

## 5.6 AuctionAnswer

**Purpose:** Seller response to an auction question.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `question` | OneToOneField(AuctionQuestion) | Required, CASCADE |
| `answered_by` | ForeignKey(User) | Required, PROTECT |
| `answer_text` | TextField | Required |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Rules:** Only the auction's seller or an authorized administrator can answer.

## 5.7 AuctionReport

**Purpose:** User report about a suspicious or inappropriate auction.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auction` | ForeignKey(Auction) | Required, CASCADE |
| `reported_by` | ForeignKey(User) | Required, PROTECT |
| `reason` | CharField(50) | Required |
| `details` | TextField | Optional |
| `status` | CharField(20) | pending, reviewed, dismissed, action_taken |
| `reviewed_by` | ForeignKey(User) | Nullable, SET_NULL |
| `reviewed_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |

---

# 6. Bidding App

## 6.1 Bid

**Purpose:** Immutable record of a bid submitted by a buyer.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auction` | ForeignKey(Auction) | Required, PROTECT |
| `bidder` | ForeignKey(User) | Required, PROTECT |
| `amount` | DecimalField(12,2) | Required |
| `is_automatic` | BooleanField | Default false |
| `created_at` | DateTimeField | Auto-created |

**Rules:** A bid must be greater than the current valid price by at least the minimum increment. Bidder cannot be the seller or restricted. Do not expose update/delete operations for bid records. Consider indexes on `(auction, -amount)` and `(auction, -created_at)`.

## 6.2 AutoBid

**Purpose:** Buyer-configured maximum automatic bid for an auction.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auction` | ForeignKey(Auction) | Required, CASCADE |
| `user` | ForeignKey(User) | Required, CASCADE |
| `maximum_amount` | DecimalField(12,2) | Required |
| `is_active` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Constraints:** Unique `(auction, user)`. Maximum must be positive. User cannot configure automatic bidding on their own auction.

## 6.3 AutoBidExecution

**Purpose:** Audit record of each automatic-bid attempt or execution.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `auto_bid` | ForeignKey(AutoBid) | Required, CASCADE |
| `triggering_bid` | ForeignKey(Bid) | Nullable, SET_NULL |
| `generated_bid` | OneToOneField(Bid) | Nullable, SET_NULL |
| `attempted_amount` | DecimalField(12,2) | Required |
| `status` | CharField(20) | executed, skipped, limit_reached, failed |
| `details` | TextField | Blank allowed |
| `created_at` | DateTimeField | Auto-created |

## 6.4 BidderRestriction

**Purpose:** Records restrictions preventing a user from bidding on an auction or platform-wide, depending on the restriction scope.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | ForeignKey(User) | Required, CASCADE |
| `auction` | ForeignKey(Auction) | Nullable, CASCADE; null means platform-wide |
| `reason` | TextField | Required |
| `restricted_by` | ForeignKey(User) | Nullable, SET_NULL |
| `starts_at` | DateTimeField | Required |
| `ends_at` | DateTimeField | Nullable |
| `is_active` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |

---

# 7. Orders App

## 7.1 Order

**Purpose:** Purchase record created for a winning auction.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order_number` | CharField(30) | Unique public identifier |
| `buyer` | ForeignKey(User) | Required, PROTECT |
| `seller` | ForeignKey(SellerProfile) | Required, PROTECT |
| `auction` | OneToOneField(Auction) | Required, PROTECT |
| `subtotal` | DecimalField(12,2) | Required |
| `delivery_fee` | DecimalField(12,2) | Default 0 |
| `discount_amount` | DecimalField(12,2) | Default 0 |
| `total_amount` | DecimalField(12,2) | Required |
| `status` | CharField(25) | pending_payment, confirmed, processing, shipped, delivered, completed, cancelled, disputed |
| `notes` | TextField | Blank allowed |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Rules:** One order per auction. Buyer must be the auction winner. Store a stable order number. Keep financial history protected from accidental deletion. `total_amount = subtotal + delivery_fee - discount_amount` and must not be negative. Copy `delivery_fee` from the auction.

## 7.2 OrderItem

**Purpose:** Snapshot of the product purchased in an order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | ForeignKey(Order) | Required, CASCADE |
| `product` | ForeignKey(Product) | Nullable, SET_NULL |
| `product_name` | CharField(200) | Snapshot |
| `product_type` | CharField(20) | physical or digital |
| `quantity` | PositiveIntegerField | Default 1 |
| `unit_price` | DecimalField(12,2) | Required |
| `line_total` | DecimalField(12,2) | Required |

**Rules:** Preserve snapshot values even if the original product is later edited or deactivated.

## 7.3 Payment

**Purpose:** Payment record associated with an order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | ForeignKey(Order) | Required, PROTECT |
| `method` | CharField(30) | cash_on_delivery, cash_collection, in_person_cash |
| `amount` | DecimalField(12,2) | Required |
| `status` | CharField(20) | pending, received, confirmed, disputed, cancelled |
| `reference` | CharField(100) | Optional manual reference |
| `recorded_by` | ForeignKey(User) | Nullable, SET_NULL |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Rules:** This table records offline payment information only. It does not process a transaction or prove that cash was actually exchanged.

## 7.4 CashPaymentConfirmation

**Purpose:** Evidence record entered when a seller records that cash was received.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `payment` | OneToOneField(Payment) | Required, CASCADE |
| `confirmed_by` | ForeignKey(User) | Required, PROTECT |
| `confirmation_note` | TextField | Optional |
| `confirmed_at` | DateTimeField | Auto-created |
| `buyer_acknowledged` | BooleanField | Default false |
| `buyer_acknowledged_at` | DateTimeField | Nullable |

**Rules:** Confirming user must be authorized for the order. This is a platform record, not independent proof or escrow.

## 7.5 PaymentStatusHistory

**Purpose:** Audit trail of payment status changes.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `payment` | ForeignKey(Payment) | Required, CASCADE |
| `old_status` | CharField(20) | Nullable |
| `new_status` | CharField(20) | Required |
| `changed_by` | ForeignKey(User) | Nullable, SET_NULL |
| `note` | TextField | Blank allowed |
| `created_at` | DateTimeField | Auto-created |

## 7.6 Shipment

**Purpose:** Physical delivery record for an order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | OneToOneField(Order) | Required, CASCADE |
| `carrier_name` | CharField(100) | Optional |
| `tracking_number` | CharField(100) | Optional |
| `status` | CharField(20) | pending, packed, shipped, in_transit, delivered, returned |
| `shipped_at` | DateTimeField | Nullable |
| `delivered_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Rules:** Normally create shipment records only for physical orders.

## 7.7 ShipmentTrackingEvent

**Purpose:** Timeline of shipment updates.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `shipment` | ForeignKey(Shipment) | Required, CASCADE |
| `status` | CharField(30) | Required |
| `location` | CharField(200) | Optional |
| `description` | TextField | Optional |
| `event_at` | DateTimeField | Required |
| `created_by` | ForeignKey(User) | Nullable, SET_NULL |
| `created_at` | DateTimeField | Auto-created |

## 7.8 DeliveryAddressSnapshot

**Purpose:** Immutable copy of the delivery address used for an order, so later address edits do not alter historical orders.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | OneToOneField(Order) | Required, CASCADE |
| `recipient_name` | CharField(150) | Required |
| `phone_number` | CharField(20) | Required |
| `address_line_1` | CharField(255) | Required |
| `address_line_2` | CharField(255) | Optional |
| `city` | CharField(100) | Required |
| `state_or_region` | CharField(100) | Optional |
| `postal_code` | CharField(20) | Optional |
| `country` | CharField(100) | Required |
| `created_at` | DateTimeField | Auto-created |

## 7.9 Invoice

**Purpose:** Platform-generated invoice record for an order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | OneToOneField(Order) | Required, PROTECT |
| `invoice_number` | CharField(30) | Unique |
| `issued_at` | DateTimeField | Auto-created |
| `subtotal` | DecimalField(12,2) | Required |
| `delivery_fee` | DecimalField(12,2) | Default 0 |
| `discount_amount` | DecimalField(12,2) | Default 0 |
| `total_amount` | DecimalField(12,2) | Required |
| `document` | FileField | Optional generated PDF |

**Rules:** Amounts must match the order. Update the invoice if a coupon is applied while the order is pending payment.

## 7.10 ReturnRequest

**Purpose:** Buyer request to return or report an issue with an eligible physical order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | ForeignKey(Order) | Required, PROTECT |
| `requested_by` | ForeignKey(User) | Required, PROTECT |
| `reason` | CharField(50) | Required |
| `description` | TextField | Required |
| `status` | CharField(20) | pending, approved, rejected, completed |
| `reviewed_by` | ForeignKey(User) | Nullable, SET_NULL |
| `reviewed_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Validate order ownership and return eligibility. This feature can be limited to physical products in the first version.

## 7.11 DigitalDeliveryAccess

**Purpose:** Records buyer access to a purchased digital asset.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order_item` | ForeignKey(OrderItem) | Required, PROTECT |
| `buyer` | ForeignKey(User) | Required, PROTECT |
| `asset_version` | ForeignKey(DigitalAssetVersion) | Required, PROTECT |
| `access_token` | UUIDField | Unique, non-guessable |
| `is_active` | BooleanField | Default true |
| `granted_at` | DateTimeField | Auto-created |
| `expires_at` | DateTimeField | Nullable |
| `download_count` | PositiveIntegerField | Default 0 |
| `last_downloaded_at` | DateTimeField | Nullable |

**Rules:** Grant only after the order's payment confirmation. Validate buyer ownership and access status on every download. Do not expose the underlying media file URL publicly.

---

# 8. Communications App

## 8.1 Conversation

**Purpose:** Conversation between users, usually a buyer and seller.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `subject` | CharField(200) | Optional |
| `auction` | ForeignKey(Auction) | Nullable, SET_NULL |
| `order` | ForeignKey(Order) | Nullable, SET_NULL |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Participants:** Use a many-to-many relationship to `User`. For a simpler first implementation, add an explicit through model only if participant-specific metadata is required; that would be an additional model beyond the 50 planned models. Ensure only participants can access the conversation.

## 8.2 Message

**Purpose:** Individual message within a conversation.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `conversation` | ForeignKey(Conversation) | Required, CASCADE |
| `sender` | ForeignKey(User) | Required, PROTECT |
| `message_text` | TextField | Required |
| `is_read` | BooleanField | Default false |
| `read_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Sender must be a conversation participant.

## 8.3 Notification

**Purpose:** In-app notification for a user.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `recipient` | ForeignKey(User) | Required, CASCADE |
| `notification_type` | CharField(50) | Required |
| `title` | CharField(200) | Required |
| `message` | TextField | Required |
| `related_auction` | ForeignKey(Auction) | Nullable, SET_NULL |
| `related_order` | ForeignKey(Order) | Nullable, SET_NULL |
| `is_read` | BooleanField | Default false |
| `created_at` | DateTimeField | Auto-created |

## 8.4 NotificationPreference

**Purpose:** User notification settings.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | OneToOneField(User) | Required, CASCADE |
| `auction_updates` | BooleanField | Default true |
| `bid_updates` | BooleanField | Default true |
| `order_updates` | BooleanField | Default true |
| `message_updates` | BooleanField | Default true |
| `promotion_updates` | BooleanField | Default false |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

## 8.5 Review

**Purpose:** Buyer review of a seller after an eligible completed order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | OneToOneField(Order) | Required, PROTECT |
| `reviewer` | ForeignKey(User) | Required, PROTECT |
| `seller` | ForeignKey(SellerProfile) | Required, PROTECT |
| `rating` | PositiveSmallIntegerField | 1 to 5 |
| `comment` | TextField | Blank allowed |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Rules:** Reviewer must be the order's buyer and order must be eligible for review. Enforce rating between 1 and 5.

## 8.6 ReviewResponse

**Purpose:** Seller response to a review.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `review` | OneToOneField(Review) | Required, CASCADE |
| `seller` | ForeignKey(SellerProfile) | Required, PROTECT |
| `response_text` | TextField | Required |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

**Rules:** Responding seller must own the review's seller profile.

---

# 9. Promotions App

## 9.1 Coupon

**Purpose:** Reusable discount code definition.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `code` | CharField(50) | Unique, normalized uppercase |
| `discount_type` | CharField(20) | percentage or fixed |
| `discount_value` | DecimalField(10,2) | Required |
| `minimum_order_amount` | DecimalField(12,2) | Default 0 |
| `maximum_discount` | DecimalField(12,2) | Nullable |
| `usage_limit` | PositiveIntegerField | Nullable |
| `per_user_limit` | PositiveIntegerField | Default 1 |
| `starts_at` | DateTimeField | Required |
| `ends_at` | DateTimeField | Required |
| `is_active` | BooleanField | Default true |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Validate date range, positive discount, and percentage limits. Coupons apply to the order total only, never to bid prices, and only while the order is pending payment.

## 9.2 Promotion

**Purpose:** Marketing campaign displayed on the marketplace.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `title` | CharField(150) | Required |
| `description` | TextField | Blank allowed |
| `banner_image` | ImageField | Optional |
| `starts_at` | DateTimeField | Required |
| `ends_at` | DateTimeField | Required |
| `is_active` | BooleanField | Default true |
| `created_by` | ForeignKey(User) | Required, PROTECT |
| `created_at` | DateTimeField | Auto-created |

## 9.3 PromotionRedemption

**Purpose:** Tracks use of a coupon or promotion by a user.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `coupon` | ForeignKey(Coupon) | Nullable, PROTECT |
| `promotion` | ForeignKey(Promotion) | Nullable, PROTECT |
| `user` | ForeignKey(User) | Required, PROTECT |
| `order` | ForeignKey(Order) | Nullable, PROTECT |
| `discount_amount` | DecimalField(12,2) | Required |
| `redeemed_at` | DateTimeField | Auto-created |

**Rules:** At least one of `coupon` or `promotion` must be set. Add a database check constraint where practical. Enforce usage limits in a transactional service.

---

# 10. Moderation App

## 10.1 Dispute

**Purpose:** Buyer-seller dispute associated with an order.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `order` | ForeignKey(Order) | Required, PROTECT |
| `opened_by` | ForeignKey(User) | Required, PROTECT |
| `reason` | CharField(50) | Required |
| `description` | TextField | Required |
| `status` | CharField(20) | open, under_review, resolved, rejected |
| `assigned_to` | ForeignKey(User) | Nullable, SET_NULL |
| `resolution` | TextField | Blank allowed |
| `resolved_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |
| `updated_at` | DateTimeField | Auto-updated |

## 10.2 DisputeMessage

**Purpose:** Message or evidence note within a dispute.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `dispute` | ForeignKey(Dispute) | Required, CASCADE |
| `sender` | ForeignKey(User) | Required, PROTECT |
| `message_text` | TextField | Required |
| `attachment` | FileField | Optional |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Only dispute participants and authorized administrators can view or add messages.

## 10.3 UserReport

**Purpose:** Report about a user or account.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `reported_user` | ForeignKey(User) | Required, PROTECT |
| `reported_by` | ForeignKey(User) | Required, PROTECT |
| `reason` | CharField(50) | Required |
| `details` | TextField | Optional |
| `status` | CharField(20) | pending, reviewed, dismissed, action_taken |
| `reviewed_by` | ForeignKey(User) | Nullable, SET_NULL |
| `reviewed_at` | DateTimeField | Nullable |
| `created_at` | DateTimeField | Auto-created |

## 10.4 AdminActionLog

**Purpose:** Audit trail of important administrator actions.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `admin_user` | ForeignKey(User) | Required, PROTECT |
| `action_type` | CharField(60) | Required |
| `target_model` | CharField(100) | Required |
| `target_object_id` | CharField(100) | Store object ID as text |
| `description` | TextField | Required |
| `created_at` | DateTimeField | Auto-created |

**Rules:** Logs should be append-only through the application interface.

---

# 11. Search App

## 11.1 SavedSearch

**Purpose:** Search filters saved by a buyer.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `user` | ForeignKey(User) | Required, CASCADE |
| `name` | CharField(100) | Required |
| `query_text` | CharField(200) | Blank allowed |
| `category` | ForeignKey(Category) | Nullable, SET_NULL |
| `product_type` | CharField(20) | Optional |
| `minimum_price` | DecimalField(12,2) | Nullable |
| `maximum_price` | DecimalField(12,2) | Nullable |
| `is_alert_enabled` | BooleanField | Default false |
| `created_at` | DateTimeField | Auto-created |

**Note:** More complex filters can be stored in a validated JSONField. Keep fields explicit for common filters and easy viva explanation.

## 11.2 SearchAlert

**Purpose:** Records that a saved search matched a newly available product or auction.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | Primary key |
| `saved_search` | ForeignKey(SavedSearch) | Required, CASCADE |
| `auction` | ForeignKey(Auction) | Nullable, SET_NULL |
| `product` | ForeignKey(Product) | Nullable, SET_NULL |
| `notification` | ForeignKey(Notification) | Nullable, SET_NULL |
| `matched_at` | DateTimeField | Auto-created |
| `is_seen` | BooleanField | Default false |

**Rules:** At least one of `auction` or `product` should be populated. Avoid generating duplicate alerts for the same saved search and listing.

---

# 12. Relationship Summary

| Parent | Relationship | Child |
|---|---|---|
| User | One-to-one | UserProfile |
| User | One-to-one (optional) | SellerProfile |
| User | One-to-many | Address |
| SellerProfile | One-to-many | Product |
| Category | One-to-many | Product |
| Brand | One-to-many | Product |
| Product | One-to-many | ProductImage |
| Product | One-to-many | ProductAttributeValue |
| Product | One-to-many | DigitalAsset |
| DigitalAsset | One-to-many | DigitalAssetVersion |
| Product | One-to-many over time | Auction |
| Auction | One-to-many | Bid |
| Auction | One-to-many | AuctionStatusHistory |
| Auction | One-to-many | AuctionQuestion |
| Auction | One-to-many | AuctionReport |
| Auction | One-to-many | AuctionWatchlist |
| Auction | One-to-one | Order |
| User | One-to-many | Bid |
| User | One-to-many | Notification |
| Order | One-to-many | OrderItem |
| Order | One-to-many | Payment |
| Payment | One-to-one | CashPaymentConfirmation |
| Payment | One-to-many | PaymentStatusHistory |
| Order | One-to-one | Shipment |
| Shipment | One-to-many | ShipmentTrackingEvent |
| Order | One-to-one | DeliveryAddressSnapshot |
| Order | One-to-one | Invoice |
| Conversation | One-to-many | Message |
| Review | One-to-one | ReviewResponse |
| Dispute | One-to-many | DisputeMessage |
| SavedSearch | One-to-many | SearchAlert |

---

# 13. Important Constraints and Indexes

Implement these in model `Meta.constraints`, indexes, and service validation where appropriate.

### Uniqueness

- `User.username` unique.
- `User.email` unique (login identity).
- `SellerProfile.user` unique.
- `SellerProfile.store_name` unique.
- `Category.slug` unique.
- `Brand.name` and `Brand.slug` unique.
- `Product.slug` unique.
- `AuctionWatchlist(user, auction)` unique.
- `ProductAttributeValue(product, attribute)` unique.
- `DigitalAssetVersion(asset, version_number)` unique.
- `AutoBid(auction, user)` unique.
- `Order.auction` one-to-one.
- `Review.order` one-to-one.
- `Coupon.code` unique.
- `SavedSearch` names may be unique per user if desired.

### Check constraints

- Prices and amounts must be zero or greater.
- Minimum bid increment must be greater than zero.
- Auction end time must be after start time.
- Review rating must be between 1 and 5.
- Promotion and coupon end dates must be after start dates.
- Percentage coupon discounts must be within the allowed range.
- Digital access download count must be zero or greater.
- Order discount must not exceed subtotal plus delivery fee.

### Useful indexes

- `Auction(status, start_at, end_at)`.
- `Bid(auction, created_at)`.
- `Bid(auction, amount)`.
- `Product(category, product_type, is_active)`.
- `Order(buyer, created_at)`.
- `Order(seller, status, created_at)`.
- `Notification(recipient, is_read, created_at)`.
- `Message(conversation, created_at)`.
- `SearchAlert(saved_search, matched_at)`.

---

# 14. Auction and Bidding Transaction Rules

The bidding service should perform the following steps as one controlled operation:

1. Load the auction and validate its status and time window.
2. Confirm the bidder is authenticated, eligible, not the seller, and not restricted.
3. Determine the current valid highest bid.
4. Validate the new amount against the minimum increment.
5. Create an immutable `Bid`.
6. Update `Auction.current_price` and any current leader reference if one is added.
7. Process applicable automatic bids according to a deterministic rule.
8. Apply an auction extension if the configured extension rule is triggered.
9. Create notifications after the successful state change.

Use `transaction.atomic()` for critical operations. SQLite is appropriate for a controlled university demo, but it has limited concurrent-write behavior and does not support Django `select_for_update()` row locking. Do not claim this schema provides production-grade concurrent auction processing. Keep the demo's bidding writes serialized where possible and test database-busy behavior.

## 15. Auction Expiry Management Command

A command such as:

```bash
python manage.py process_expired_auctions
```

should:

- Find auctions whose `end_at` has passed and whose status is eligible for completion.
- Process each auction only once.
- Determine the highest valid bid.
- Mark the auction unsold if no valid bid exists or the reserve price is not met, if reserve pricing is enabled.
- Otherwise set the winner and sold status.
- Create exactly one order for the auction, with its invoice.
- Create the order item and delivery-address snapshot when applicable.
- Generate buyer and seller notifications.
- Record the status change in `AuctionStatusHistory`.

The command must be safe to run repeatedly without creating duplicate orders.

## 16. Cash Payment and Delivery Rules

- Cash payment is recorded, not electronically processed.
- Physical products can use cash on delivery or cash on collection. Cash is recorded after delivery or collection, so these orders can be confirmed and shipped while payment is pending.
- Digital products require an agreed in-person cash handover or another practical offline arrangement.
- A seller's confirmation is a platform record and not independent proof of payment.
- Digital delivery access is granted only after the required confirmation and authorization checks.
- Physical shipment records should not be required for digital-only orders.
- Store a delivery address snapshot for physical orders so historical orders remain accurate.

## 17. Important Implementation Decisions and Simplifications

1. **Custom user model first:** Configure `AUTH_USER_MODEL` before creating the first migration.
2. **Keep services explicit:** Use `bidding/services.py`, `auctions/services.py`, and `orders/services.py` for core business operations.
3. **Avoid unnecessary infrastructure:** Use Django management commands for periodic tasks in the university demo.
4. **Digital files are private:** Do not link directly to public media URLs for purchased files.
5. **Keep bid history immutable:** Do not provide edit/delete endpoints for bids.
6. **Use snapshots:** Preserve product and delivery information on completed order records.
7. **Do not overstate cash payments:** The application records seller confirmations; it does not provide escrow or payment-gateway guarantees.
8. **SQLite limitations:** SQLite is suitable for development and a controlled demo, not a high-volume real-time auction marketplace.
9. **Model count:** The 50 models are a planned design target. Do not create meaningless tables merely to reach the count; each model should support a clear feature or audit requirement.
10. **Scope management:** Implement core authentication, catalog, auctions, bidding, and orders before optional promotions, advanced search alerts, and extended moderation workflows.

---

## 18. Suggested Implementation Order

1. `accounts`: User, UserProfile, Address, SellerProfile, SellerVerificationDocument.
2. `catalog`: Category, Brand, Product, ProductImage, ProductAttribute, ProductAttributeValue, DigitalAsset, DigitalAssetVersion.
3. `auctions`: Auction and its supporting history, watchlist, question, answer, extension, and report models.
4. `bidding`: Bid first, then automatic bidding and restrictions.
5. `orders`: Order, OrderItem, Payment, and cash confirmation before shipment and digital delivery.
6. `communications`: Conversations, messages, notifications, and reviews.
7. `moderation`: Reports, disputes, and admin logs.
8. `promotions` and `search`: Implement after the core marketplace workflow works.

**End of schema specification.**
