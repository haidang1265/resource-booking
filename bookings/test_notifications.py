"""Test email thông báo kết quả duyệt (FR-08, US-09)."""

from smtplib import SMTPException
from unittest import mock

from django.conf import settings
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.test import override_settings
from django.urls import reverse

from . import notifications
from .models import Booking
from .services import (
    BookingRuleError,
    approve_booking,
    cancel_booking,
    create_booking,
    reject_booking,
)
from .test_decision_views import DecisionViewTestCase
from .test_decisions import DecisionTestCase
from .test_services import NOW, at

S = Booking.Status


class MailTestCase(DecisionTestCase):
    def setUp(self):
        owner = self.users["owner"]
        owner.email = "nv@demo.local"
        owner.first_name = "Nhân viên Một"
        owner.save()
        self.users["approver"].first_name = "Người duyệt Một"
        self.users["approver"].email = "duyet1@demo.local"  # để bắt lỗi gửi nhầm cho người duyệt
        self.users["approver"].save()

    def decide(self, action, booking, *args):
        """Chạy thao tác và thực thi các hàm hẹn gửi sau commit, như khi giao dịch thật commit."""
        with self.captureOnCommitCallbacks(execute=True):
            return action(self.users["approver"], booking.pk, *args, now=NOW)


class ApproveMailTests(MailTestCase):
    def test_approve_sends_one_email_to_the_requester(self):
        booking = self.pending()
        self.decide(approve_booking, booking)
        (message,) = mail.outbox
        self.assertEqual(message.to, ["nv@demo.local"])
        self.assertEqual(message.subject, "[Đặt lịch] Lượt đặt Phòng họp A đã được duyệt")

    def test_body_names_resource_time_and_decider(self):
        booking = self.pending()
        self.decide(approve_booking, booking)
        body = mail.outbox[0].body
        for text in ("Chào Nhân viên Một", "Phòng họp A", "09:00–10:00 ngày 14/12/2026", "Người xử lý: Người duyệt Một"):
            self.assertIn(text, body)
        self.assertNotIn("Lý do", body)

    def test_body_includes_purpose_and_link(self):
        booking = self.pending()
        booking.purpose = "Họp nhóm dự án"
        booking.save()
        with override_settings(SITE_URL="https://dat-lich.example/"):
            self.decide(approve_booking, booking)
        body = mail.outbox[0].body
        self.assertIn("Mục đích: Họp nhóm dự án", body)
        self.assertIn("https://dat-lich.example/bookings/mine/", body)

    def test_multi_day_time_is_spelled_out(self):
        booking = self.pending()
        Booking.objects.filter(pk=booking.pk).update(end_at=at(10, day=15))
        self.decide(approve_booking, booking)
        self.assertIn("09:00 14/12/2026 đến 10:00 15/12/2026", mail.outbox[0].body)


class RejectMailTests(MailTestCase):
    def test_reject_email_carries_the_reason(self):
        booking = self.pending()
        self.decide(reject_booking, booking, "Phòng đang sửa chữa")
        (message,) = mail.outbox
        self.assertEqual(message.subject, "[Đặt lịch] Lượt đặt Phòng họp A bị từ chối")
        self.assertIn("Lý do: Phòng đang sửa chữa", message.body)
        self.assertIn("bị từ chối", message.body)


class NoMailTests(MailTestCase):
    def test_requester_without_email_gets_nothing_but_decision_stands(self):
        owner = self.users["owner"]
        owner.email = ""
        owner.save()
        booking = self.pending()
        self.decide(approve_booking, booking)
        self.assertEqual(mail.outbox, [])
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.APPROVED)

    def test_failed_decisions_send_nothing(self):
        booking = self.pending()
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            for call in (
                lambda: approve_booking(self.users["owner"], booking.pk, now=NOW),  # tự duyệt
                lambda: reject_booking(self.users["approver"], booking.pk, "", now=NOW),  # thiếu lý do
                lambda: approve_booking(self.users["stranger"], booking.pk, now=NOW),  # không phụ trách
                lambda: approve_booking(self.users["approver"], booking.pk, now=at(9, 30)),  # quá giờ
            ):
                with self.assertRaises((BookingRuleError, PermissionDenied)):
                    call()
        self.assertEqual((mail.outbox, callbacks), ([], []))

    def test_invalid_transition_sends_nothing(self):
        booking = self.pending()
        self.decide(reject_booking, booking, "không phù hợp")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(BookingRuleError):
                approve_booking(self.users["approver"], booking.pk, now=NOW)
        self.assertEqual(mail.outbox, [])

    def test_create_and_cancel_send_nothing(self):
        with self.captureOnCommitCallbacks(execute=True):
            booking = self.pending()
            cancel_booking(self.users["admin"], booking.pk, "đổi kế hoạch", now=NOW)
        self.assertEqual(mail.outbox, [])

    def test_nothing_is_sent_before_commit(self):
        booking = self.pending()
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            approve_booking(self.users["approver"], booking.pk, now=NOW)
        self.assertEqual(mail.outbox, [])
        self.assertEqual(len(callbacks), 1)

    def test_rollback_sends_nothing(self):
        booking = self.pending()
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with mock.patch("bookings.services._log", side_effect=RuntimeError("lỗi ghi nhật ký")):
                with self.assertRaises(RuntimeError):
                    approve_booking(self.users["approver"], booking.pk, now=NOW)
        self.assertEqual((mail.outbox, callbacks), ([], []))


class MailFailureTests(MailTestCase):
    def test_smtp_failure_is_logged_and_does_not_undo_the_decision(self):
        booking = self.pending()
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=SMTPException("máy chủ không trả lời")):
            with self.assertLogs("bookings.notifications", "ERROR") as logs:
                result = self.decide(approve_booking, booking)
        self.assertEqual(result.status, S.APPROVED)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.APPROVED)
        self.assertIn(f"#{booking.pk}", logs.output[0])
        self.assertIn(f"{settings.EMAIL_HOST}:{settings.EMAIL_PORT}", logs.output[0])

    def test_header_injection_in_resource_name_does_not_break_the_decision(self):
        self.room.name = "Phòng A\nBcc: ke-xau@example.com"
        self.room.save()
        booking = self.pending()
        with self.assertLogs("bookings.notifications", "ERROR"):
            self.decide(approve_booking, booking)
        booking.refresh_from_db()
        self.assertEqual((booking.status, mail.outbox), (S.APPROVED, []))

    def test_send_function_reports_whether_it_sent(self):
        booking = self.pending()
        self.assertFalse(notifications.send_decision_email(booking.pk))  # lượt còn chờ duyệt, chưa có kết quả
        self.assertEqual(mail.outbox, [])
        approve_booking(self.users["approver"], booking.pk, now=NOW)
        self.assertTrue(notifications.send_decision_email(booking.pk))

    def test_smtp_timeout_is_bounded(self):
        self.assertEqual(settings.EMAIL_TIMEOUT, 10)


class MailThroughViewsTests(DecisionViewTestCase):
    def setUp(self):
        super().setUp()
        self.users["owner"].email = "nv@demo.local"
        self.users["owner"].save()

    def test_approve_over_http_sends_email(self):
        booking = self.pending()
        self.login("approver")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.post("approve", booking)
        self.assertEqual(response.status_code, 302)
        self.assertEqual([m.to for m in mail.outbox], [["nv@demo.local"]])

    def test_reject_over_http_sends_reason(self):
        booking = self.pending()
        self.login("approver")
        with self.captureOnCommitCallbacks(execute=True):
            self.post("reject", booking, reason="Trùng lịch bảo trì")
        self.assertIn("Trùng lịch bảo trì", mail.outbox[0].body)

    def test_forbidden_approve_sends_nothing(self):
        booking = self.pending()
        self.login("other")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.post("approve", booking)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(mail.outbox, [])
