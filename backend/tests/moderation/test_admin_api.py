from datetime import timedelta

from django.utils import timezone

from accounts.models import SellerVerificationDocument, User
from config.factories import MarketplaceTestCase

from moderation.models import AdminActionLog, UserReport


class AdminApiTests(MarketplaceTestCase):
    def setUp(self):
        super().setUp()
        self.boss = User.objects.create_superuser(
            "boss", "boss@test.com", "pass12345"
        )

    def send(self, user, url, data=None, method="post"):
        self.client.force_login(user)
        return getattr(self.client, method)(
            f"/api/admin/{url}", data or {}, content_type="application/json"
        )

    def test_moderator_approves_auction(self):
        auction = self.make_auction(status="pending")
        response = self.send(self.admin, f"auctions/{auction.pk}/approve/")
        self.assertEqual(response.json()["status"], "active")
        self.assertEqual(AdminActionLog.objects.count(), 1)

    def test_normal_user_is_blocked(self):
        self.assertEqual(self.send(self.buyer, "auctions/", method="get").status_code, 403)

    def test_only_administrators_list_users(self):
        self.assertEqual(self.send(self.admin, "users/", method="get").status_code, 403)
        self.assertEqual(self.send(self.boss, "users/", method="get").status_code, 200)

    def test_rejection_needs_reason(self):
        auction = self.make_auction(status="pending")
        response = self.send(self.admin, f"auctions/{auction.pk}/reject/")
        self.assertEqual(response.status_code, 400)

    def test_moderator_approves_seller(self):
        self.seller.verification_status = "pending"
        self.seller.save()
        self.send(self.admin, f"sellers/{self.seller.pk}/approve/")
        self.seller.refresh_from_db()
        self.assertEqual(self.seller.verification_status, "approved")
        self.assertTrue(self.owner.notifications.filter(title="Seller account").exists())

    def test_restriction_blocks_bidding(self):
        auction = self.make_auction()
        data = {"user_id": self.buyer.pk, "reason": "abuse"}
        self.assertEqual(self.send(self.admin, "restrictions/", data).status_code, 201)
        self.client.force_login(self.buyer)
        response = self.client.post(
            f"/api/auctions/{auction.pk}/bids/", {"amount": 1000},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_staff_cannot_be_restricted(self):
        data = {"user_id": self.admin.pk, "reason": "test"}
        self.assertEqual(self.send(self.boss, "restrictions/", data).status_code, 400)

    def test_document_review(self):
        document = SellerVerificationDocument.objects.bulk_create([
            SellerVerificationDocument(
                seller=self.seller, document_type="cnic",
                document_file="verification/id.pdf",
            )
        ])[0]
        response = self.send(self.admin, f"documents/{document.pk}/approve/")
        self.assertEqual(response.json()["status"], "approved")

    def test_report_review(self):
        report = UserReport.objects.create(
            reported_user=self.other, reported_by=self.buyer, reason="spam"
        )
        response = self.send(self.admin, f"reports/users/{report.pk}/dismiss/")
        self.assertEqual(response.json()["status"], "dismissed")

    def test_only_administrator_creates_category(self):
        data = {"name": "Watches"}
        self.assertEqual(self.send(self.admin, "categories/", data).status_code, 403)
        self.assertEqual(self.send(self.boss, "categories/", data).status_code, 201)

    def test_bad_coupon_value_is_rejected(self):
        now = timezone.now()
        data = {
            "code": "x1", "discount_type": "percentage", "discount_value": "abc",
            "starts_at": now.isoformat(),
            "ends_at": (now + timedelta(days=1)).isoformat(),
        }
        self.assertEqual(self.send(self.boss, "coupons/", data).status_code, 400)

    def test_administrator_manages_moderators(self):
        self.send(self.boss, f"users/{self.other.pk}/make-moderator/")
        self.other.refresh_from_db()
        self.assertTrue(self.other.is_staff)
        self.send(self.boss, f"users/{self.other.pk}/remove-moderator/")
        self.other.refresh_from_db()
        self.assertFalse(self.other.is_staff)

    def test_cannot_deactivate_yourself(self):
        response = self.send(self.boss, f"users/{self.boss.pk}/deactivate/")
        self.assertEqual(response.status_code, 400)