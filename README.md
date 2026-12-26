# BidSphere – Online Auction & Bidding Platform

**BidSphere** is a full-featured online auction and bidding marketplace built with Django and SQLite. It allows users to buy and sell physical and digital products through time-limited auctions.

Sellers can publish products, create auctions, monitor bids, and manage orders. Buyers can explore listings, place bids, maintain watchlists, communicate with sellers, and purchase products after winning auctions.

The platform also includes seller verification, automatic bidding, notifications, reviews, promotions, order management, dispute resolution, and an administrative dashboard.

## 1. Project Objectives

- Develop a functional online auction marketplace.
- Support auctions for physical and digital products.
- Implement a bidding system with server-side validation.
- Provide separate buyer, seller, and administrator experiences.
- Manage auction lifecycles, winners, orders, and offline cash payments.
- Maintain a relational database with at least 50 meaningful application models.
- Demonstrate Django development, database relationships, authentication, business logic, and full-stack web development.

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11 to 3.14, Django 5.2 LTS |
| Database | SQLite (university project) |
| Pages | Django templates, Bootstrap 5, vanilla JavaScript, Chart.js (dashboard charts) |
| Fonts and icons | Manrope and Inter (Google Fonts), Bootstrap Icons, loaded from a CDN |

### Architecture decisions

- SQLite is the primary database for this university project.
- Users log in with their email address. The custom User model is set up for this before the first migration.
- The project uses Django 5.2 LTS (`Django>=5.2,<6.0`).
- A custom Django User model will be configured before the first migration.
- Django ORM will handle database operations.
- Business logic will be separated from views using service modules where appropriate.
- Auction expiry and scheduled tasks will use Django management commands.
- Payments will be recorded as offline cash transactions; no payment gateway is integrated.
- Product images and digital files will use Django media storage.
- Redis, Celery, WebSockets, and other external infrastructure are not required for the planned demonstration.
- One Django project. `backend/` holds all apps; `frontend/` holds templates and static files.
- Pages are rendered by the server (`web` app). JavaScript calls the JSON API under `/api/` for actions such as bidding, watching and saving forms, using the same session login and CSRF protection.
- Users log in with their email address.
- All prices are in PKR. All payments are offline cash.
- Roles: buyer, seller (a buyer with a store), moderator (`is_staff`) and administrator (`is_superuser`). Moderators review listings, sellers, reports and disputes; administrators also manage users, categories, brands, coupons, promotions and read the activity log.

## 3. User Roles

### Buyer

Buyers can register, manage their profiles, browse and search auctions, filter listings, view seller and product details, place bids, configure automatic bidding, maintain watchlists, view bid history, receive notifications, view won auctions, manage orders, track delivery, message sellers, submit eligible reviews, create reports or disputes, and save searches.

### Seller

Sellers can manage seller profiles, submit verification documents, create physical and digital product listings, upload images and digital files, create auctions, set starting prices and minimum increments, schedule auctions, submit listings for approval, monitor bids, answer buyer questions, communicate with buyers, process orders, record cash payment confirmations, manage shipments, grant digital product access, and respond to reviews.

A single user account can act as both a buyer and a seller.

### Administrator

Administrators can manage users, review seller verification requests, approve or reject auction listings, manage categories and brands, monitor auctions, review reports, restrict users, resolve disputes, manage promotions and coupons, view platform statistics, and inspect administrative activity logs.

## 4. Core Features

### 4.1 Authentication and profiles

- Registration and email-based login.
- Secure password hashing through Django.
- User profile management.
- Buyer and seller capabilities.
- Seller verification.
- Multiple shipping addresses.
- Account status management.

### 4.2 Product catalog

BidSphere supports two product types.

**Physical products:** electronics, watches, furniture, vehicles, collectibles, clothing, and other tangible goods.

**Digital products:** ebooks, software, design templates, digital artwork, graphics, and downloadable resources.

Products can contain a name, description, category, optional brand, product type, condition, images, custom attributes, and seller information. Digital assets and their versions are stored separately. Digital files must not be publicly accessible before the required purchase and payment-confirmation conditions are met.

### 4.3 Auction management

Sellers create auctions for registered products. An auction can contain a starting price, current highest bid, minimum increment, start and end dates, status, optional reserve price, delivery fee set by the seller, watchlists, and buyer questions.

Auction statuses:

1. Draft
2. Pending Approval
3. Rejected
4. Scheduled
5. Active
6. Ended
7. Sold
8. Unsold
9. Cancelled

Administrators approve or reject listings before they become available to buyers. The reason for a rejection is recorded in the auction status history.

Sellers can optionally enable auction extensions. A bid placed within the configured window before the end time extends the auction by a set number of seconds, up to a maximum number of extensions.

### 4.4 Bidding system

When a buyer places a bid, the bidding service validates that:

- The auction exists and is active.
- The auction has not expired.
- The bidder is not the seller.
- The bidder is not restricted.
- The amount satisfies the minimum increment.
- Any automatic-bidding rules are respected.

If valid, the bid is stored as a historical record, the auction's highest bid is updated, and relevant notifications are generated. Users cannot edit or delete submitted bid records.

### 4.5 Automatic bidding

A buyer can configure a maximum automatic-bidding amount. For example, with a current bid of Rs. 10,000, a minimum increment of Rs. 500, and a maximum limit of Rs. 15,000, the system may raise the buyer's bid by the required increment when outbid, without exceeding the configured limit. Each execution is recorded.

### 4.6 Watchlists and questions

Buyers can add auctions to watchlists, remove them, monitor current prices, and receive important auction notifications. Buyers can also ask questions about listings, and sellers can respond.

### 4.7 Orders and cash payments

When an auction ends, the highest valid bidder wins if the reserve price (when set) has been met, and an order is generated. Buyer and seller are notified.

The order total is the winning bid plus the delivery fee, minus any coupon discount. Digital orders have no delivery fee.

BidSphere records offline cash payments rather than processing payments electronically:

- **Cash on Delivery** (physical products): paid when the item is delivered.
- **Cash on Collection** (physical products): paid when the buyer collects the item.
- **In-person cash handover** (digital products): paid before download access is granted.

The seller records receipt of cash, and the platform stores the confirmation and payment status. BidSphere is not an escrow service and does not independently guarantee offline payments.

### 4.8 Physical delivery

Sellers can prepare orders, create shipment records, add tracking information, and update delivery statuses. Buyers can monitor shipment progress from their dashboards.

### 4.9 Digital delivery

Sellers upload digital assets to private media storage. After the auction is won and payment is confirmed, the seller can grant the buyer controlled download access. Access and asset versions can be tracked.

### 4.10 Messaging and notifications

Buyers and sellers can communicate through conversations and messages. Notifications can cover auction approval, new bids, being outbid, auction ending, winning, order creation, payment confirmation, shipment updates, messages, reviews, and disputes. Users can configure notification preferences.

### 4.11 Reviews and ratings

Eligible buyers can review sellers after completed purchases. Reviews support ratings, written feedback, and seller responses.

### 4.12 Promotions

The platform supports promotional campaigns and discount coupons with expiry dates, usage restrictions, and redemption history. Coupon discounts apply to the order total only and never change bid prices. A coupon can be applied only while the order is pending payment, and the invoice is updated to match.

### 4.13 Reports and disputes

Users can report suspicious listings or users. Buyers and sellers can participate in disputes, exchange messages, and receive an administrative resolution.

### 4.14 Saved searches

Buyers can save search criteria and receive alerts when matching listings become available.

### 4.15 Invoices and returns

An invoice is generated for each order. Buyers can request a return for eligible physical orders, and the seller or an administrator reviews the request.

## 5. Django Application Architecture

| Application | Responsibilities |
|---|---|
| `accounts` | Authentication, profiles, addresses, seller verification |
| `catalog` | Products, categories, brands, images, attributes, digital assets |
| `auctions` | Auction creation, approval, scheduling, expiry, lifecycle, auction reports |
| `bidding` | Bid validation, bidding history, automatic bidding, bidder restrictions |
| `orders` | Orders, payments, invoices, shipping, returns, digital delivery |
| `communications` | Messaging, notifications, reviews and responses |
| `promotions` | Coupons, campaigns and redemptions |
| `moderation` | Disputes, user reports and administrative logs |
| `search` | Saved searches and search alerts |
| `web` | Server-rendered pages: marketplace, auction and bidding pages, buyer, seller and staff dashboards, static pages |

### Proposed project structure

```text
BidSphere/
├── backend/
│   ├── config/          settings, URLs, shared API helpers, test factories
│   ├── accounts/ catalog/ auctions/ bidding/ orders/
│   ├── communications/ promotions/ moderation/ search/
│   ├── web/             page views, queries, template tags
│   ├── tests/           one folder of tests per app
│   ├── media/           public uploads (git-ignored)
│   ├── private_media/   digital files and documents (git-ignored)
│   └── manage.py
├── frontend/
│   ├── templates/       base, includes, components, marketplace, auctions, buyer, seller, staff, pages
│   └── static/          css, js, images
├── README.md
└── DATABASE_SCHEMA.md
```

Each Django app owns its models, views, URLs, and supporting code. Business logic that should not live directly in views will be placed in service modules.

## 6. Database Design

BidSphere plans **50 application-owned models**, grouped as follows:

| Module | Models |
|---|---:|
| Accounts | 5 |
| Product Catalog | 8 |
| Auctions | 7 |
| Bidding | 4 |
| Orders and Payments | 11 |
| Communications and Reviews | 6 |
| Promotions | 3 |
| Moderation | 4 |
| Search | 2 |
| **Total** | **50** |

The complete proposed fields, relationships, constraints, and indexes are documented in `DATABASE_SCHEMA.md`. Django also creates framework-managed tables for authentication, permissions, sessions, and migrations; these are additional to the 50 application models.

### Main relationships

- A user has one profile and may have a seller profile.
- A user can own multiple addresses and products.
- A category contains multiple products.
- A product can have multiple images and attributes.
- A product can have multiple auctions over time, but only one active auction at a time.
- An auction receives multiple bids and can have multiple watchlist entries.
- A completed auction can generate one winning order.
- An order contains one or more order items and can have payment and shipment records.
- A shipment contains multiple tracking events.
- Conversations contain messages.
- Users receive notifications and can submit eligible reviews.
- Disputes contain messages and administrative decisions.

## 7. Core Business Workflows

### Seller creates an auction

1. Seller registers or logs in.
2. Seller completes the required verification process.
3. Seller creates a product listing and uploads its information and images.
4. Seller selects physical or digital product type.
5. Seller creates an auction with starting price, increment, and schedule.
6. Auction is submitted for approval.
7. Administrator reviews the listing.
8. Approved auctions become scheduled or active.

### Buyer places a bid

1. Buyer opens an active auction.
2. Buyer reviews product information and bid history.
3. Buyer enters a bid amount.
4. The bidding service validates the request.
5. The bid is saved.
6. The highest bid is updated.
7. Relevant users receive notifications.
8. Updated bidding history is displayed.

### Auction ends

1. A scheduled management command checks expired auctions.
2. The system processes each eligible auction once.
3. If there are no valid bids, or the reserve price is not met, the auction becomes unsold.
4. Otherwise, the highest valid bidder is selected.
5. The auction is marked sold.
6. An order and its invoice are generated.
7. Buyer and seller are notified.

### Order completion

**Cash on Delivery**

1. Buyer and seller confirm the delivery arrangement.
2. The seller ships the item and updates tracking.
3. The item is delivered and the buyer pays in cash.
4. The seller records cash receipt.
5. The order is marked completed.

**Cash on Collection**

1. Buyer and seller arrange the collection.
2. The buyer collects the item and pays in cash.
3. The seller records cash receipt.
4. The order is marked completed.

**Digital products**

1. Buyer and seller arrange the cash handover.
2. The seller records cash receipt.
3. The seller grants download access.
4. The order is marked completed.

## 8. Important Business Rules

1. A seller cannot bid on their own auction.
2. Only active, unexpired auctions accept bids.
3. Every bid must satisfy the minimum increment.
4. Submitted bids cannot be edited or deleted by users.
5. A product cannot have multiple simultaneously active auctions.
6. Only eligible sellers can submit auctions.
7. Only approved auctions can become active.
8. An auction can have only one winning order.
9. Only eligible buyers can submit reviews.
10. Digital assets must not be publicly accessible.
11. Digital delivery access requires the required payment confirmation.
12. Cash payment records identify who confirmed receipt.
13. Users cannot access or modify records they are not authorized to manage.
14. An auction with an unmet reserve price does not produce an order.

Critical operations will use server-side validation and database transactions. SQLite is suitable for a controlled university demonstration, but it is not intended to provide production-grade high-concurrency auction processing. SQLite does not support Django's `select_for_update()` row-locking behavior; concurrent write handling must therefore be kept simple and tested.

## 9. Frontend Design Direction

The interface will have a modern marketplace appearance.

- Primary color: Deep Navy.
- Secondary color: Electric Blue.
- Background: White and light gray.
- Success indicators: Green.
- Warning and error indicators: Red.
- Responsive layouts for desktop, tablet, and mobile.

### Main interfaces

**Public marketplace:** homepage, auction listings, category pages, product details, search results, seller profiles.

**Buyer dashboard:** overview, bids, won auctions, watchlist, orders, messages, notifications, saved searches, reviews.

**Seller dashboard:** overview, products, auctions, bidding activity, orders, shipments, messages, reviews, performance statistics.

**Administrator dashboard:** statistics, users, seller verification, categories, auction approvals, reports, disputes, promotions, administrative logs.

Chart.js will be used for relevant seller and administrator analytics.

## 10. Auction Expiry and Scheduled Processing

A Django management command will process expired auctions:

```bash
python manage.py process_expired_auctions
```

The command will identify eligible expired auctions, determine whether valid bids exist, select a winner where applicable, update auction status, generate orders, and create notifications.

The command can be run manually during development or through a local scheduler such as Windows Task Scheduler or cron. Other periodic operations may activate scheduled auctions, expire promotions, or generate saved-search alerts.

## 11. Security and Validation

Planned measures include:

- Django password hashing.
- Authentication and role-based authorization.
- CSRF protection.
- Server-side form and bid validation.
- Django ORM for database access.
- File type and size validation.
- Private access to digital assets.
- Ownership checks for user records.
- Protection against unauthorized bid modification.
- Transactional handling of critical operations.

## 12. Development Roadmap

| Phase | Tasks |
|---|---|
| 1. Foundation | Django setup, custom user model, authentication |
| 2. Accounts | Profiles, addresses, seller verification |
| 3. Catalog | Categories, brands, products, images, attributes |
| 4. Auctions | Creation, approval, scheduling, expiry |
| 5. Bidding | Validation, history, automatic bidding |
| 6. Orders | Winner selection, order creation, payment records |
| 7. Delivery | Shipment tracking, digital delivery |
| 8. Communications | Messaging, notifications, reviews |
| 9. Promotions | Coupons and campaigns |
| 10. Moderation | Reports, disputes, administrative controls |
| 11. Frontend | Marketplace, buyer, seller and admin interfaces |
| 12. Testing | Business rules, permissions, database integrity |

## 13. Testing Requirements

Important scenarios include registration and login, role permissions, seller verification, product creation, auction approval, invalid bids, minimum increments, multiple bids, automatic-bidding limits, auction expiry, winner selection, duplicate order prevention, cash confirmation, shipment updates, digital download restrictions, unauthorized access, reviews, and disputes.

## 14. Project Setup

### Prerequisites

- Python 3.11 to 3.13.
- pip.
- Git.
- Visual Studio Code or another code editor.

### Installation

```bash
git clone <repository-url>
cd BidSphere

python -m venv venv
```

Activate the environment on Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
cd backend
pip install -r requirements.txt
```

Apply migrations:

```bash
python manage.py makemigrations
python manage.py migrate
```

Create an administrator:

```bash
python manage.py createsuperuser
```

Start the development server:

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in a browser.

## 15. Expected Outcome

The completed BidSphere application will provide a functional online auction marketplace with buyer and seller accounts, physical and digital product listings, auction creation and approval, bidding and automatic bidding, auction scheduling and expiry, winner selection, orders, cash payment records, physical and digital delivery workflows, messaging, notifications, reviews, promotions, dispute resolution, and administrative dashboards.

The goal is to deliver a well-structured, user-friendly, demonstrable Django application showcasing relational database design, backend development, frontend development, authentication, and practical business logic.

## 16. Known limitations

- There is no password-reset by email; users can change their password while logged in.
- Live updates use a light 5-second poll (`/api/live/`) while a tab is visible, not websockets. Prices, badges, chat and order status refresh on their own, but a change can take up to 5 seconds to appear.
- Auctions close only when `process_expired_auctions` runs.
- Dispute attachments can be added in the admin, not yet on the dispute page.
- Payments are recorded by sellers; BidSphere does not verify them.

---

**Project Name:** BidSphere  
**Project Type:** Full-Stack Web Application  
**Domain:** E-Commerce / Online Auctions  
**Backend:** Django  
**Database:** SQLite  
**Frontend:** HTML, CSS, Bootstrap 5, JavaScript  
**Planned Application Models:** 50  
**Payment Method:** Offline Cash Payments  
**Product Types:** Physical and Digital
