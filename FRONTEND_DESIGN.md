# BidSphere — Frontend Design Specification

**Document:** `FRONTEND_DESIGN.md`  
**Project:** BidSphere – Online Auction & Bidding Platform  
**Status:** Design direction approved; implementation details to be refined during development  
**Currency:** Pakistani Rupees (PKR / Rs.)  
**Primary layout target:** Desktop, with responsive tablet and mobile layouts

---

## 1. Design Vision

BidSphere should feel like a **modern, premium auction house** rather than a conventional e-commerce store. Its visual language should combine the clarity of a minimal marketplace with the editorial presentation and confidence of a luxury auction platform.

The interface must make products feel important, auctions feel engaging, and bidding feel clear and trustworthy. Premium styling must not come at the expense of usability: users should always be able to understand the current price, auction status, time remaining, and next action.

### Approved design decisions

| Area | Decision |
|---|---|
| Overall style | Modern and minimal |
| Brand palette | White, blue and green |
| Theme | Light and dark modes with a user-controlled toggle |
| Experience | Premium auction house |
| Responsive priority | Desktop first; fully responsive on smaller screens |
| Homepage | Premium hero combined with editorial collections |
| Product cards | Hybrid: premium imagery plus visible auction information |
| Browsing | Curated collections plus grid/list toggle |
| Currency | PKR only |
| Auction detail layout | Combination of large product imagery and editorial content |
| Bidding panel | Prominent panel with price, countdown, bid input and action |
| Bid history | Table plus expandable history |
| Bid action | Dedicated bidding page |
| Authentication | Login required before bidding |
| Seller presentation | Compact seller card linking to a detailed profile |

---

## 2. Brand Identity and Visual System

### 2.1 Brand personality

BidSphere should communicate:

- Premium and curated
- Trustworthy and transparent
- Modern, clean and confident
- Competitive without looking noisy
- Accessible to both casual buyers and serious collectors

Avoid excessive gradients, heavy shadows, bright promotional banners, crowded layouts, and overly playful shopping visuals.

### 2.2 Suggested color palette

The following values are a starting point. They can be tuned during implementation while retaining the approved white, blue and green direction.

| Token | Suggested value | Usage |
|---|---|---|
| Primary blue | `#1769E0` | Primary actions, links, selected states |
| Deep navy | `#14263D` | Brand depth, dark surfaces, headings where appropriate |
| Success green | `#16865B` | Successful bids, confirmed states, positive feedback |
| Main background (light) | `#FFFFFF` | Main page background |
| Soft surface (light) | `#F5F7FA` | Cards, panels and alternate sections |
| Main text (light) | `#17212F` | Primary text |
| Muted text (light) | `#687586` | Metadata and supporting text |
| Border (light) | `#E4E9F0` | Dividers and card outlines |
| Main background (dark) | `#101722` | Dark-mode page background |
| Surface (dark) | `#182332` | Cards, panels and navigation |
| Elevated surface (dark) | `#202E40` | Menus, dialogs and elevated panels |
| Main text (dark) | `#F3F6FA` | Primary dark-mode text |
| Muted text (dark) | `#A7B3C2` | Supporting dark-mode text |
| Border (dark) | `#2D3A4B` | Dark-mode outlines |

Use green selectively for success and positive states, not as a competing primary brand color. Red should be reserved for errors, destructive actions, and urgent negative states.

### 2.3 Typography

Use a restrained, highly readable type system.

Suggested pairing:

- **Headings:** `DM Sans` or `Manrope`
- **Body and interface:** `Inter`

If external font loading is unavailable, use a clean system sans-serif fallback.

Guidelines:

- Use strong, concise page headings.
- Use larger editorial headings for featured collections and auction titles.
- Keep metadata smaller and muted, but readable.
- Use tabular numerals for prices, bid counts and countdowns where possible.
- Avoid using too many font weights or decorative typefaces.

### 2.4 Spacing, borders and surfaces

- Use a consistent spacing scale based on 4px increments.
- Prefer subtle 1px borders over heavy shadows.
- Use modest corner radii; avoid making every component excessively rounded.
- Reserve larger rounded surfaces for prominent hero panels, dialogs and featured content.
- Maintain generous whitespace around editorial imagery.
- Keep dashboard layouts denser than public marketing pages, without making them cramped.

### 2.5 Iconography

Use one consistent line-icon family throughout the application. Icons should support labels rather than replace important text. Avoid mixing emoji, filled icons and multiple unrelated icon styles in the main interface.

---

## 3. Global Layout and Navigation

### 3.1 Desktop header

Use a premium two-level navigation system.

**Primary navigation row**

- BidSphere wordmark/logo
- Auctions
- Collections
- Search
- Watchlist
- Account/profile menu
- Login or account action for signed-out visitors

The search control should be prominent and easy to access, without overwhelming the brand identity.

**Secondary category row**

A restrained horizontal category navigation row for browsing key categories. It may include a category dropdown or a horizontally scrollable category list when space is limited.

Do not overload the header with every category. The full category catalogue belongs on a dedicated browse page or menu.

### 3.2 Header behavior

- Keep the header visually stable and consistent across public pages.
- A compact or sticky header may be used while scrolling, provided it does not consume too much screen space.
- Search should remain easy to reach.
- On mobile, collapse navigation into a menu and preserve quick access to search, account and watchlist.
- Show clear active states for the current section.
- Do not show seller/admin navigation to users who do not have the relevant permissions.

### 3.3 Footer

The footer should include:

- BidSphere logo and a short platform description
- Browse auctions and collections links
- Buyer help and selling information
- About/contact links
- Terms, privacy and auction policies
- Relevant social links, if the project includes them

Keep the footer clean and structured rather than turning it into a large directory.

---

## 4. Homepage

The homepage should blend a premium auction-house landing page with useful marketplace discovery.

### 4.1 Hero section

Use a large editorial hero with:

- A carefully selected featured auction or collection
- High-quality product photography
- A short headline and concise supporting copy
- A clear call to action, such as “Explore Auction”
- Optional auction status or ending information when relevant

The hero should not look like a generic rotating advertising carousel. Prefer one strong featured story at a time. If multiple hero items are eventually supported, use restrained controls and avoid auto-advancing content.

### 4.2 Homepage content order

Recommended section order:

1. **Hero / Featured Auction** — the main visual introduction.
2. **Ending Soon** — active auctions approaching their end time.
3. **Curated Collections** — editorial groupings selected by the platform.
4. **Featured Auctions** — selected listings across categories.
5. **Newly Listed** — recently published approved auctions.
6. **Popular Categories** — visual category entry points.
7. **Physical Products** — selected physical-product auctions.
8. **Digital Products** — selected digital-product auctions.
9. **Top-rated Sellers** — seller discovery and trust signals.
10. **Footer** — platform and policy navigation.

Sections should only render when they have relevant content. Avoid empty carousels or placeholder sections in the finished application.

### 4.3 Homepage content behavior

- “Ending Soon” should be based on actual auction end times.
- Featured and curated content should be controlled by platform/admin data, not hardcoded product examples.
- Category cards should link to filtered browse pages.
- Product cards should link to their auction detail pages.
- Seller cards should link to seller profiles.
- All prices should display in PKR.
- The page should remain visually balanced when there are few listings.

---

## 5. Auction Cards and Browsing

### 5.1 Product/auction card design

Use a hybrid card: premium product presentation with clear auction information.

Each card should normally show:

- Product image
- Product or auction title
- Category or a restrained product-type label
- Current highest bid, or starting price when there are no bids
- Time remaining or a clear auction status
- Bid count, where useful
- Watchlist control
- A subtle link or action to view the auction

Do not crowd the card with every product specification. Detailed information belongs on the auction page.

### 5.2 Card behavior

- Use consistent image ratios within a grid.
- Images should use an appropriate crop without distorting products.
- Provide a subtle hover treatment on desktop.
- Make the card's main area open the auction detail page.
- Keep the watchlist action independently clickable.
- Show clear states for scheduled, active, ended, sold and unsold auctions.
- Do not imply that an ended auction is still accepting bids.

### 5.3 Browse auctions page

Include:

- Page title and concise introduction
- Search input
- Category filters
- Product type filter (physical/digital)
- Auction status filter
- Price range
- Ending-time or listing-date sort
- Relevant additional filters, such as condition or brand, when available
- Result count
- Grid/list toggle
- Pagination

### 5.4 Grid and list views

The user explicitly selected a grid/list toggle.

**Grid view**
- Image-led cards
- Consistent card dimensions
- Useful for visual discovery and collections

**List view**
- More compact rows
- Smaller product image
- More room for title, current bid, end time, bid count and seller
- Useful for comparing multiple auctions quickly

Persist the selected view during the current browsing session if practical. Do not require a complex preference system for this behavior.

### 5.5 Curated collections

Collections should feel editorial rather than like ordinary filter chips. Examples include:

- Rare Finds
- Modern Design
- Collector's Picks
- Ending This Week
- Under-the-Radar Auctions

These are examples of possible collection themes, not required hardcoded records. Actual collection content should come from available platform data or administrator configuration.

---

## 6. Auction Detail Page

This is the most important public-facing page in BidSphere. It should make the item feel special while keeping the bidding process unmistakable.

### 6.1 Layout

Use a combination of:

- Large product imagery and gallery
- A prominent bidding panel
- Editorial product information and supporting sections

On desktop, the main content should generally use a two-column composition: product imagery on one side and the bidding panel on the other. The exact balance can be adjusted to suit image proportions and content length.

Below the primary section, provide detailed information in clearly separated sections.

### 6.2 Product gallery

Include:

- Large primary image
- Thumbnail gallery
- Image switching
- Clear image scaling and cropping
- Optional full-screen/lightbox viewing

For digital products, use appropriate previews or cover artwork. Never expose the downloadable original asset through a public image URL.

### 6.3 Prominent bidding panel

The bidding panel must make the following information easy to identify:

- Current highest bid
- Starting price when no bids exist
- Minimum bid increment
- Time remaining
- Number of bids
- Auction status
- Primary “Place a Bid” action

The panel should have clear visual hierarchy and sufficient contrast in both themes.

The countdown must use the auction's actual end timestamp. When the auction expires, the interface must stop presenting the auction as available for bidding and show the correct final status once confirmed by the backend.

### 6.4 Dedicated bidding page

The selected behavior is to navigate to a **separate bidding page** when the user chooses to bid.

The page should include:

- Auction title and compact product summary
- Current highest bid
- Minimum allowed next bid
- Bid amount input
- Clear validation guidance
- Confirmation summary before submission where appropriate
- Final submit action
- Link back to the auction details

The bid form must clearly explain the minimum acceptable amount. The server remains authoritative: all bid rules must be validated on the backend, regardless of frontend validation.

**Authentication requirement:** Users must log in before placing a bid. If a signed-out visitor selects “Place a Bid”, redirect them to login and then return them to the intended auction/bidding flow after successful authentication.

### 6.5 Auction information sections

Include the approved information set:

- Product description
- Specifications and attributes
- Current and starting price
- Minimum bid increment
- Auction start and end details
- Bid count and bid history
- Seller information
- Shipping or collection information
- Auction terms
- Questions and answers
- Similar auctions

Use tabs, anchored sections or clearly separated content blocks. Do not hide essential bidding information behind tabs.

### 6.6 Bid history

Use both:

1. A concise bid-history table showing recent activity.
2. An expandable full-history view for users who want more detail.

Show only information permitted by the platform's privacy rules. Use bidder aliases or partially masked identities rather than exposing unnecessary personal information.

Each entry can show bid amount and timestamp. Do not expose private account details.

### 6.7 Seller presentation

Show a compact seller card near the auction information with:

- Seller display name
- Verification indicator, if verified
- Rating and review count, if available
- Link to view the full seller profile

The full seller profile should contain more detailed information and other active listings.

### 6.8 Auction states

The page must adapt to the actual auction state:

- Draft: visible only to its owner and authorized administrators.
- Pending approval: visible only where permitted; not publicly bid-able.
- Scheduled: show start date/time and upcoming status.
- Active: show current bid, countdown and bidding action.
- Ended: show that bidding has closed.
- Sold: show the completed auction state without accepting bids.
- Unsold: explain that the auction ended without a winning bid.
- Cancelled: show that the auction is no longer available.

---

## 7. Authentication and Account Experience

Create clean, consistent pages for:

- Registration
- Login
- Logout confirmation only if needed
- Password reset
- Profile setup/editing
- Address management
- Seller onboarding and verification

### UX requirements

- Use clear labels and inline validation messages.
- Preserve entered form data when safe and practical.
- Explain why a field is required.
- Show password visibility controls where appropriate.
- Provide clear success and error feedback.
- Keep forms focused and avoid unnecessary fields.
- Clearly distinguish buyer account access from seller onboarding.

A single account can use buyer and seller capabilities. Do not force users to create separate accounts for each role.

---

## 8. Buyer Dashboard

The buyer dashboard should be a private workspace, visually consistent with the public site but optimized for frequent tasks.

### 8.1 Dashboard layout

Use a left sidebar on desktop with a responsive drawer or menu on smaller screens. The main content area should prioritize actionable information.

### 8.2 Buyer navigation

- Overview
- My Bids
- Won Auctions
- Watchlist
- Orders
- Messages
- Notifications
- Saved Searches
- Reviews
- Addresses
- Account Settings

### 8.3 Buyer overview

Show useful summary cards such as:

- Active bids
- Auctions ending soon that the buyer is watching
- Won auctions requiring action
- Active orders
- Unread messages/notifications

Below the summary, show recent bid activity and upcoming auction deadlines.

Do not fill the dashboard with decorative charts that do not help the buyer take action.

### 8.4 My Bids

Include:

- Auction/product
- Buyer's latest bid
- Current highest bid
- Bid status (leading/outbid/ended)
- Time remaining or final status
- Link to auction

Provide filters for active, outbid and ended auctions.

### 8.5 Won Auctions and Orders

Clearly separate winning an auction from completing an order. Show any required next step, such as contacting the seller or arranging cash payment.

Order pages should show status, items, seller, payment confirmation state, and delivery information where applicable.

### 8.6 Watchlist and Saved Searches

- Watchlist: auctions the buyer has explicitly saved.
- Saved searches: reusable search criteria and matching alerts.

Keep these as distinct features with clear labels.

---

## 9. Seller Dashboard

The seller dashboard should focus on listing management, auction performance and order fulfilment.

### 9.1 Seller navigation

- Overview
- Products
- Create Product
- Auctions
- Create Auction
- Bidding Activity
- Orders
- Shipments
- Messages
- Reviews
- Promotions, if seller access is supported
- Seller Profile
- Verification
- Settings

### 9.2 Seller overview

Show:

- Total listings
- Active auctions
- Scheduled auctions
- Completed/sold auctions
- Orders needing attention
- Recent bids
- Recent messages
- Relevant sales or auction activity charts

Only display metrics supported by stored data.

### 9.3 Product creation flow

Use a guided, manageable form:

1. Basic product information
2. Category, brand and product type
3. Condition and attributes
4. Images
5. Physical or digital-specific details
6. Review and save

For digital products, explain file privacy and upload restrictions. For physical products, collect relevant shipping/collection details.

### 9.4 Auction creation flow

Use a clear sequence:

1. Select an existing product or create one.
2. Enter starting price.
3. Set minimum bid increment.
4. Configure start and end dates.
5. Configure optional auction settings.
6. Review the listing.
7. Submit for administrator approval.

Show a clear status after submission: draft, pending approval, scheduled, active or rejected where applicable.

### 9.5 Auction management

Provide a table/list of seller auctions with:

- Product
- Current bid
- Bid count
- Start/end time
- Status
- Relevant action menu

Actions must depend on auction state and permissions. Do not show edit/cancel actions that cannot legally or safely be performed after bidding has begun.

### 9.6 Order fulfilment

Show orders grouped by their next required action. Sellers should be able to:

- Review order details
- Record cash receipt
- Add shipment details
- Add tracking events
- Confirm relevant delivery steps
- Provide digital access after the required payment confirmation

---

## 10. Administrator Dashboard

The administrator interface should be efficient, data-focused and consistent with the BidSphere design system. It does not need the same editorial presentation as the public marketplace.

### 10.1 Admin navigation

- Overview
- Users
- Seller Verification
- Products
- Auction Approvals
- Auctions
- Reports
- Disputes
- Categories
- Brands
- Promotions
- Coupons
- Activity Logs
- Settings

### 10.2 Admin overview

Show operational metrics such as:

- Registered users
- Verified sellers
- Pending seller verifications
- Pending auction approvals
- Active auctions
- Completed auctions
- Open reports and disputes
- Orders requiring attention

Charts should answer practical questions, such as auction activity over time or listing volume by category.

### 10.3 Moderation interfaces

Use searchable tables with filters, status indicators and clear detail views.

Administrative actions should include:

- Approve/reject seller verification
- Approve/reject auction listings
- Review user and auction reports
- Restrict bidding where justified
- Review and resolve disputes
- Manage categories and promotions

Important actions should require confirmation and be recorded in the administrative activity log.

---

## 11. Supporting Pages and Components

The following pages and shared components should be included as the relevant modules are implemented.

### Public/supporting pages

- Category landing page
- Search results
- Collection page
- Seller profile
- Help/FAQ
- About BidSphere
- Contact page
- Terms and conditions
- Privacy policy
- Auction rules

### Reusable components

- Main header and category navigation
- Footer
- Auction/product card
- Seller card
- Category tile
- Price display
- Countdown timer
- Auction status label
- Bid history table
- Pagination
- Search bar
- Filter sidebar/drawer
- Grid/list toggle
- Form controls
- Confirmation dialog
- Toast/alert feedback
- Empty state
- Loading state
- Error state
- Breadcrumbs

Reusable components should have consistent spacing, typography, behavior and theme support.

---

## 12. Dark Mode

Both light and dark themes are required.

### Requirements

- Provide a visible theme toggle in the account/menu area.
- Use semantic color tokens rather than hardcoding colors in every component.
- Maintain readable contrast for text, controls, borders and status indicators.
- Ensure product imagery remains visually accurate.
- Ensure tables, forms, dropdowns, dialogs and charts support both themes.
- Persist the user's theme preference where practical.
- Use the light theme as the initial default unless the user has already selected a preference.

Dark mode should feel intentionally designed, not like a simple inversion of the light theme.

---

## 13. Responsive Design

Desktop is the primary design target, but all important workflows must work on mobile.

### Desktop

- Full two-level navigation
- Multi-column auction grids
- Two-column auction detail layout
- Sidebar dashboards
- Expanded tables and filters

### Tablet

- Reduced grid columns
- Collapsible filters
- More compact navigation
- Dashboard sidebar may collapse
- Auction detail columns may stack when necessary

### Mobile

- Compact header with menu and search access
- Single-column product cards or compact list rows
- Stacked auction detail layout
- Bidding panel placed prominently near the product summary
- Dashboard navigation as a drawer or compact menu
- Tables converted to readable cards or horizontally scrollable regions where appropriate
- Touch-friendly controls and sufficient spacing
- No horizontal page overflow

The mobile layout should preserve the same functionality, not merely shrink the desktop page.

---

## 14. Interaction and Feedback

Every important action should provide clear feedback.

Examples:

- Add/remove from watchlist
- Submit a bid
- Save product
- Create auction
- Submit listing for approval
- Confirm cash payment
- Update shipment
- Send message
- Submit review
- Report listing

Use:

- Inline validation for form errors
- Toasts or alerts for successful actions
- Confirmation dialogs for destructive or consequential actions
- Loading indicators for operations in progress
- Empty states with a useful next action
- Disabled states when an action is unavailable

Never rely on color alone to communicate status. Pair status colors with text or icons.

### Auction countdowns

- Display time remaining clearly.
- Use the backend auction end timestamp as the source of truth.
- Handle expired auctions gracefully.
- Do not imply that a countdown alone guarantees the auction is still open; the server must validate every bid.

---

## 15. Accessibility and Usability

- Use semantic HTML elements.
- Associate form labels with their inputs.
- Ensure keyboard navigation for menus, dialogs and controls.
- Provide visible focus indicators.
- Use sufficient text/background contrast.
- Provide descriptive alternative text for meaningful product images.
- Avoid conveying important information through color alone.
- Use clear button labels and link text.
- Ensure countdown and status information is understandable without relying solely on animation.

---

## 16. Frontend Technology and Implementation Guidance

The approved project stack is:

- Django templates
- HTML5
- CSS3
- Bootstrap 5
- Vanilla JavaScript
- Chart.js for selected dashboard charts

### Implementation principles

1. Use a shared base template for common page structure.
2. Organize templates by Django application or user-facing area.
3. Keep reusable UI pieces in template partials/includes.
4. Keep CSS organized around shared design tokens and components.
5. Use JavaScript only where interaction requires it.
6. Keep server-side validation authoritative.
7. Render user-specific actions only when permissions allow them.
8. Use pagination for long listings and tables.
9. Use clear loading, empty and error states.
10. Avoid adding a frontend framework or complex infrastructure unless a real project requirement justifies it.

### Suggested template organization

```text
templates/
├── base.html
├── includes/
│   ├── header.html
│   ├── category_nav.html
│   ├── footer.html
│   ├── messages.html
│   └── pagination.html
├── components/
│   ├── auction_card.html
│   ├── seller_card.html
│   ├── countdown.html
│   └── status_badge.html
├── marketplace/
│   ├── home.html
│   ├── browse.html
│   ├── collection.html
│   └── search_results.html
├── auctions/
│   ├── detail.html
│   └── place_bid.html
├── accounts/
├── buyer/
├── seller/
└── admin_dashboard/
```

This is a suggested template organization and can be adjusted to match the final Django app structure.

---

## 17. Frontend Acceptance Checklist

### Brand and global layout
- [ ] Minimal, premium auction-house visual direction
- [ ] White, blue and green brand palette
- [ ] Light and dark themes
- [ ] Desktop-first responsive layout
- [ ] Two-level navigation
- [ ] Consistent footer and shared components

### Homepage and discovery
- [ ] Editorial featured hero
- [ ] Ending Soon section
- [ ] Curated Collections
- [ ] Featured Auctions
- [ ] Newly Listed
- [ ] Popular Categories
- [ ] Physical Products
- [ ] Digital Products
- [ ] Top-rated Sellers
- [ ] Grid/list browsing toggle
- [ ] Search, filters and sorting

### Auction experience
- [ ] Premium product gallery
- [ ] Prominent bidding panel
- [ ] Current bid and minimum increment
- [ ] Accurate countdown and auction status
- [ ] Dedicated bidding page
- [ ] Login required before bidding
- [ ] Bid history table and expandable history
- [ ] Product details and specifications
- [ ] Seller card and full profile link
- [ ] Questions and answers
- [ ] Similar auctions

### Dashboards
- [ ] Buyer dashboard
- [ ] Seller dashboard
- [ ] Administrator dashboard
- [ ] Role-appropriate navigation and actions
- [ ] Responsive dashboard layouts

### Supporting behavior
- [ ] Clear form validation and feedback
- [ ] Empty, loading and error states
- [ ] Accessible controls and keyboard navigation
- [ ] Mobile-friendly layouts
- [ ] PKR price formatting throughout

---

## 18. Final Design Principle

**BidSphere should look and feel like a premium auction house, while remaining as straightforward to use as a modern marketplace.**

Product presentation should create desire; auction information should create clarity; and every important action should feel trustworthy and deliberate. The interface should remain elegant, consistent and practical across the public marketplace, buyer workspace, seller workspace and administrator tools.
