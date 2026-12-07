"""Test nhật ký thao tác (BR-14): mỗi lần chuyển trạng thái để lại đúng một dòng, trong cùng giao dịch."""

from unittest import mock

from django.contrib import admin as django_admin
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from resources.models import Resource

from .models import AuditLog, Booking
from .services import (
    BookingRuleError,
    approve_booking,
    cancel_booking,
    create_booking,
    reject_booking,
)
from .test_decisions import DecisionTestCase, make_users
from .test_services import NOW, add_weekday_hours, at

S = Booking.Status


def entries(booking=None):
    qs = AuditLog.objects.order_by("id")
    return list(qs.filter(booking=booking) if booking else qs)


class AuditOnCreateTests(DecisionTestCase):
    def test_pending_booking_logs_creation(self):
        booking = self.pending()
        (log,) = entries(booking)
        self.assertEqual((log.from_status, log.to_status), ("", S.PENDING))
        self.assertEqual(log.actor, self.users["owner"])
        self.assertEqual(log.at, NOW)
        self.assertEqual(log.action_label, "Tạo lượt đặt")

    def test_auto_approved_resource_logs_approved(self):
        free = Resource.objects.create(name="Máy chiếu", requires_approval=False)
        add_weekday_hours(free)
        booking = create_booking(self.users["owner"], free, at(9), at(10), now=NOW)
        (log,) = entries(booking)
        self.assertEqual((log.from_status, log.to_status), ("", S.APPROVED))
        self.assertEqual(log.action_label, "Tạo lượt đặt (tự duyệt)")

    def test_rejected_attempts_leave_no_log(self):
        self.pending()
        before = AuditLog.objects.count()
        with self.assertRaises(BookingRuleError):  # trùng lịch
            create_booking(self.users["other"], self.room, at(9), at(10), now=NOW)
        with self.assertRaises(BookingRuleError):  # ngoài giờ mở cửa
            create_booking(self.users["other"], self.room, at(20), at(21), now=NOW)
        self.assertEqual(AuditLog.objects.count(), before)


class AuditOnDecisionTests(DecisionTestCase):
    def test_approve_logs_actor_and_transition(self):
        booking = self.pending()
        approve_booking(self.users["approver"], booking.pk, now=NOW)
        log = entries(booking)[-1]
        self.assertEqual((log.from_status, log.to_status), (S.PENDING, S.APPROVED))
        self.assertEqual(log.actor, self.users["approver"])
        self.assertEqual(log.action_label, "Duyệt")

    def test_reject_logs_reason(self):
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "  Phòng đang sửa  ", now=NOW)
        log = entries(booking)[-1]
        self.assertEqual((log.from_status, log.to_status), (S.PENDING, S.REJECTED))
        self.assertEqual(log.reason, "Phòng đang sửa")
        self.assertEqual(log.action_label, "Từ chối")

    def test_cancel_logs_from_either_state(self):
        for make_booking, old in ((self.pending, S.PENDING), (self.approved, S.APPROVED)):
            booking = make_booking(start=at(13), end=at(14))
            cancel_booking(self.users["owner"], booking.pk, "đổi kế hoạch", now=NOW)
            log = entries(booking)[-1]
            self.assertEqual((log.from_status, log.to_status), (old, S.CANCELLED))
            self.assertEqual(log.reason, "đổi kế hoạch")
            self.assertEqual(log.actor, self.users["owner"])
            booking.refresh_from_db()
            self.assertEqual(booking.status, S.CANCELLED)

    def test_admin_cancel_records_admin_as_actor(self):
        booking = self.pending()
        cancel_booking(self.users["admin"], booking.pk, now=NOW)
        self.assertEqual(entries(booking)[-1].actor, self.users["admin"])

    def test_full_lifecycle_has_one_entry_per_transition_in_order(self):
        booking = self.approved()
        cancel_booking(self.users["owner"], booking.pk, now=NOW)
        trail = [(log.from_status, log.to_status) for log in entries(booking)]
        self.assertEqual(trail, [("", S.PENDING), (S.PENDING, S.APPROVED), (S.APPROVED, S.CANCELLED)])

    def test_failed_decisions_leave_no_log(self):
        booking = self.pending()
        before = AuditLog.objects.count()
        for call in (
            lambda: approve_booking(self.users["owner"], booking.pk, now=NOW),  # tự duyệt
            lambda: reject_booking(self.users["approver"], booking.pk, "  ", now=NOW),  # thiếu lý do
            lambda: cancel_booking(self.users["approver"], booking.pk, now=NOW),  # không phải chủ lượt
            lambda: approve_booking(self.users["stranger"], booking.pk, now=NOW),  # không phụ trách
        ):
            with self.assertRaises((BookingRuleError, PermissionDenied)):
                call()
        self.assertEqual(AuditLog.objects.count(), before)

    def test_invalid_transitions_leave_no_log(self):
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "không phù hợp", now=NOW)
        before = AuditLog.objects.count()
        with self.assertRaises(BookingRuleError):
            approve_booking(self.users["approver"], booking.pk, now=NOW)
        with self.assertRaises(BookingRuleError):
            cancel_booking(self.users["owner"], booking.pk, now=NOW)
        self.assertEqual(AuditLog.objects.count(), before)

    def test_too_late_leaves_no_log(self):
        booking = self.pending(start=at(9), end=at(10))
        before = AuditLog.objects.count()
        later = at(9, 30)
        with self.assertRaises(BookingRuleError):
            approve_booking(self.users["approver"], booking.pk, now=later)
        with self.assertRaises(BookingRuleError):
            cancel_booking(self.users["owner"], booking.pk, now=later)
        self.assertEqual(AuditLog.objects.count(), before)


class AuditAtomicityTests(DecisionTestCase):
    def test_status_change_rolls_back_if_logging_fails(self):
        booking = self.pending()
        with mock.patch("bookings.services._log", side_effect=RuntimeError("lỗi ghi nhật ký")):
            with self.assertRaises(RuntimeError):
                approve_booking(self.users["approver"], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.PENDING)
        self.assertIsNone(booking.decided_by)

    def test_booking_is_not_created_if_logging_fails(self):
        with mock.patch("bookings.services._log", side_effect=RuntimeError("lỗi ghi nhật ký")):
            with self.assertRaises(RuntimeError):
                create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)
        self.assertFalse(Booking.objects.exists())


class AuditAppendOnlyTests(DecisionTestCase):
    def test_existing_entry_cannot_be_saved_again(self):
        log = entries(self.pending())[0]
        log.reason = "sửa lén"
        with self.assertRaises(RuntimeError):
            log.save()
        log.refresh_from_db()
        self.assertEqual(log.reason, "")

    def test_django_admin_is_read_only(self):
        model_admin = django_admin.site._registry[AuditLog]
        request = mock.Mock()
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))


class AuditPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = make_users()
        cls.room = Resource.objects.create(name="Phòng họp A", requires_approval=True)
        cls.room.approvers.add(cls.users["approver"])
        add_weekday_hours(cls.room)

    def setUp(self):
        patcher = mock.patch("django.utils.timezone.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.url = reverse("bookings:audit")

    def login(self, who):
        self.client.force_login(self.users[who])

    def test_anonymous_goes_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_non_admins_get_403(self):
        for who in ("owner", "approver"):
            self.login(who)
            self.assertEqual(self.client.get(self.url).status_code, 403, who)

    def test_admin_sees_entries_with_actor_and_reason(self):
        booking = create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)
        reject_booking(self.users["approver"], booking.pk, "Phòng đang sửa", now=NOW)
        self.login("admin")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        for text in ("Tạo lượt đặt", "Từ chối", "Phòng đang sửa", "Phòng họp A", "nv", "duyet1", "09:00–10:00"):
            self.assertContains(response, text)

    def test_newest_first(self):
        booking = create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)
        approve_booking(self.users["approver"], booking.pk, now=at(8))
        self.login("admin")
        content = self.client.get(self.url).content.decode()
        self.assertLess(content.index("Duyệt</strong>"), content.index("Tạo lượt đặt</strong>"))

    def test_filter_by_result(self):
        a = create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)
        b = create_booking(self.users["other"], self.room, at(11), at(12), now=NOW)
        approve_booking(self.users["approver"], a.pk, now=NOW)
        reject_booking(self.users["approver"], b.pk, "đủ chỗ rồi", now=NOW)
        self.login("admin")
        response = self.client.get(self.url, {"status": "REJECTED"})
        self.assertContains(response, "đủ chỗ rồi")
        self.assertEqual(response.content.decode().count("<tr>") - 1, 1)  # chỉ một dòng dữ liệu
        self.assertEqual(len(response.context["page"].object_list), 1)

    def test_unknown_filter_is_ignored(self):
        create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)
        self.login("admin")
        response = self.client.get(self.url, {"status": "XYZ"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["page"].object_list), 1)

    def test_pagination_keeps_filter(self):
        booking = create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)
        for _ in range(30):
            AuditLog.objects.create(
                booking=booking, actor=self.users["admin"], from_status=S.PENDING, to_status=S.CANCELLED, at=NOW
            )
        self.login("admin")
        first = self.client.get(self.url, {"status": "CANCELLED"})
        self.assertEqual(len(first.context["page"].object_list), 25)
        self.assertContains(first, "?page=2&amp;status=CANCELLED".replace("&amp;", "&"))
        second = self.client.get(self.url, {"status": "CANCELLED", "page": 2})
        self.assertEqual(len(second.context["page"].object_list), 5)

    def test_empty_state(self):
        self.login("admin")
        self.assertContains(self.client.get(self.url), "Chưa có thao tác nào")

    def test_deleted_actor_is_shown(self):
        booking = create_booking(self.users["other"], self.room, at(9), at(10), now=NOW)
        AuditLog.objects.filter(booking=booking).update(actor=None)
        self.login("admin")
        self.assertContains(self.client.get(self.url), "(đã xóa)")

    def test_nav_link_only_for_admin(self):
        self.login("admin")
        self.assertContains(self.client.get(reverse("accounts:home")), reverse("bookings:audit"))
        for who in ("owner", "approver"):
            self.login(who)
            self.assertNotContains(self.client.get(reverse("accounts:home")), reverse("bookings:audit"))
