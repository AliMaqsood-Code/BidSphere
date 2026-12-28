from django.core.exceptions import PermissionDenied, ValidationError

from config.factories import MarketplaceTestCase

from moderation import services
from moderation.models import AdminActionLog


class ModerationTests(MarketplaceTestCase):
    def open(self, order=None, user=None):
        return services.open_dispute(
            order or self.make_order(), user or self.buyer, "damaged", "Broken"
        )

    def test_dispute_marks_order(self):
        self.assertEqual(self.open().order.status, "disputed")

    def test_outsider_cannot_open(self):
        with self.assertRaises(PermissionDenied):
            self.open(user=self.other)

    def test_only_one_open_dispute(self):
        order = self.make_order()
        self.open(order)
        with self.assertRaises(ValidationError):
            self.open(order)

    def test_resolving_restores_status_and_logs(self):
        dispute = services.resolve_dispute(self.open(), self.admin, "Refunded")
        self.assertEqual(dispute.order.status, "pending_payment")
        self.assertEqual(AdminActionLog.objects.count(), 1)

    def test_normal_user_cannot_resolve(self):
        with self.assertRaises(PermissionDenied):
            services.resolve_dispute(self.open(), self.buyer, "Done")

    def test_log_cannot_be_changed(self):
        log = services.log_action(self.admin, "test", self.other, "Note")
        with self.assertRaises(ValidationError):
            log.save()

    def test_cannot_report_yourself(self):
        with self.assertRaises(ValidationError):
            services.report_user(self.buyer, self.buyer, "spam")