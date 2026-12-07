"""Test giao diện duyệt, từ chối, hủy: TC-08, TC-09, TC-13, TC-14 qua yêu cầu HTTP."""

from unittest import mock

from django.test import Client, TestCase
from django.urls import reverse

from resources.models import Resource

from .models import Booking
from .services import approve_booking, create_booking, reject_booking
from .test_decisions import make_users
from .test_services import NOW, add_weekday_hours, at

S = Booking.Status


class DecisionViewTestCase(TestCase):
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

    def login(self, who):
        self.client.force_login(self.users[who])

    def pending(self, start=at(9), end=at(10), user="owner"):
        return create_booking(self.users[user], self.room, start, end, now=NOW)

    def post(self, name, booking, **data):
        return self.client.post(reverse(f"bookings:{name}", args=[booking.pk]), data)

    def status_of(self, booking):
        booking.refresh_from_db()
        return booking.status


class PendingQueueViewTests(DecisionViewTestCase):
    def test_assigned_approver_sees_queue(self):
        self.pending()
        self.login("approver")
        response = self.client.get(reverse("bookings:pending"))
        self.assertContains(response, "Phòng họp A")
        self.assertContains(response, "nv")
        self.assertContains(response, "Từ chối")

    def test_staff_gets_403(self):  # TC-08
        self.login("owner")
        self.assertEqual(self.client.get(reverse("bookings:pending")).status_code, 403)

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("bookings:pending"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_unassigned_approver_sees_empty_queue(self):
        self.pending()
        self.login("stranger")
        response = self.client.get(reverse("bookings:pending"))
        self.assertContains(response, "Không có lượt đặt nào đang chờ bạn duyệt")

    def test_nav_link_only_for_approvers(self):
        self.login("owner")
        self.assertNotContains(self.client.get(reverse("bookings:mine")), reverse("bookings:pending"))
        self.login("approver")
        self.assertContains(self.client.get(reverse("bookings:mine")), reverse("bookings:pending"))


class ApproveViewTests(DecisionViewTestCase):
    def test_approver_approves_and_sees_message(self):
        booking = self.pending()
        self.login("approver")
        response = self.post("approve", booking)
        self.assertEqual(response["Location"], reverse("bookings:pending"))
        self.assertEqual(self.status_of(booking), S.APPROVED)
        self.assertContains(self.client.get(response["Location"]), "Đã duyệt lượt đặt")

    def test_messages_use_full_name_like_the_queue_page(self):
        self.users["owner"].first_name, self.users["owner"].last_name = "Nhân viên", "Một"
        self.users["owner"].save()
        approved, rejected = self.pending(), self.pending(start=at(11), end=at(12))
        self.login("approver")
        self.assertContains(self.client.get(self.post("approve", approved)["Location"]), "của Nhân viên Một")
        self.assertContains(self.client.get(self.post("reject", rejected, reason="Lý do")["Location"]), "của Nhân viên Một")

    def test_staff_post_is_forbidden_and_changes_nothing(self):  # TC-08
        booking = self.pending()
        for who in ("owner", "other"):
            self.login(who)
            self.assertEqual(self.post("approve", booking).status_code, 403, who)
            self.assertEqual(self.post("reject", booking, reason="x").status_code, 403, who)
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_unassigned_approver_is_forbidden(self):
        booking = self.pending()
        self.login("stranger")
        self.assertEqual(self.post("approve", booking).status_code, 403)
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_anonymous_post_is_sent_to_login(self):
        booking = self.pending()
        response = self.post("approve", booking)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_get_is_not_allowed(self):
        booking = self.pending()
        self.login("approver")
        for name in ("approve", "reject", "cancel"):
            self.assertEqual(self.client.get(reverse(f"bookings:{name}", args=[booking.pk])).status_code, 405, name)
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_post_without_csrf_token_is_rejected(self):
        booking = self.pending()
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.users["approver"])
        response = strict.post(reverse("bookings:approve", args=[booking.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_cannot_approve_own_booking(self):
        booking = self.pending(user="approver")
        self.login("approver")
        response = self.post("approve", booking)
        self.assertEqual(self.status_of(booking), S.PENDING)
        self.assertContains(self.client.get(response["Location"]), "không thể tự duyệt")

    def test_approving_a_rejected_booking_shows_error(self):  # TC-13
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "Phòng đang sửa", now=NOW)
        self.login("approver")
        response = self.post("approve", booking)
        self.assertContains(self.client.get(response["Location"]), "không thể duyệt")
        self.assertEqual(self.status_of(booking), S.REJECTED)

    def test_unknown_booking_is_404(self):
        self.login("admin")
        for name in ("approve", "reject", "cancel"):
            response = self.client.post(reverse(f"bookings:{name}", args=[999999]), {"reason": "x"})
            self.assertEqual(response.status_code, 404, name)


class RejectViewTests(DecisionViewTestCase):
    def test_reject_without_reason_is_refused(self):  # TC-14
        booking = self.pending()
        self.login("approver")
        response = self.post("reject", booking, reason="   ")
        self.assertContains(self.client.get(response["Location"]), "lý do từ chối")
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_reject_with_reason_and_owner_sees_it(self):  # US-06
        booking = self.pending()
        self.login("approver")
        response = self.post("reject", booking, reason="Phòng đang sửa chữa")
        self.assertRedirects(response, reverse("bookings:pending"))
        self.assertEqual(self.status_of(booking), S.REJECTED)
        self.login("owner")
        mine = self.client.get(reverse("bookings:mine"))
        self.assertContains(mine, "Từ chối")
        self.assertContains(mine, "Phòng đang sửa chữa")

    def test_rejected_booking_leaves_queue(self):
        booking = self.pending()
        self.login("approver")
        self.post("reject", booking, reason="Lý do")
        self.assertContains(self.client.get(reverse("bookings:pending")), "Không có lượt đặt nào")


class CancelViewTests(DecisionViewTestCase):
    def test_owner_cancels_and_slot_is_free_again(self):  # US-07, TC-10
        booking = self.pending()
        self.login("owner")
        response = self.post("cancel", booking)
        self.assertRedirects(response, reverse("bookings:mine"))
        self.assertEqual(self.status_of(booking), S.CANCELLED)
        calendar = self.client.get(reverse("resources:calendar", args=[self.room.pk]) + "?week=2026-12-14")
        self.assertContains(calendar, "&date=2026-12-14&start=09:00")

    def test_other_staff_cannot_cancel(self):  # TC-09
        booking = self.pending()
        self.login("other")
        self.assertEqual(self.post("cancel", booking).status_code, 403)
        self.assertEqual(self.status_of(booking), S.PENDING)

    def test_admin_can_cancel_with_reason(self):
        booking = self.pending()
        self.login("admin")
        self.post("cancel", booking, reason="Phòng bảo trì")
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.decision_reason), (S.CANCELLED, "Phòng bảo trì"))

    def test_cancel_after_start_shows_error(self):
        started = Booking.objects.create(
            resource=self.room, user=self.users["owner"], start_at=at(8, 30, day=7), end_at=at(9, 30, day=7), status=S.APPROVED
        )
        self.login("owner")
        response = self.post("cancel", started)
        self.assertContains(self.client.get(response["Location"]), "đã bắt đầu")
        self.assertEqual(self.status_of(started), S.APPROVED)

    def test_my_bookings_offers_cancel_only_before_start(self):
        future = self.pending()
        started = Booking.objects.create(
            resource=self.room, user=self.users["owner"], start_at=at(8, 30, day=7), end_at=at(9, 30, day=7), status=S.APPROVED
        )
        self.login("owner")
        page = self.client.get(reverse("bookings:mine"))
        self.assertContains(page, reverse("bookings:cancel", args=[future.pk]))
        self.assertNotContains(page, reverse("bookings:cancel", args=[started.pk]))
        self.assertContains(page, "Đang diễn ra")
