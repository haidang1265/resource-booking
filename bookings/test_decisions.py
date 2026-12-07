"""Test duyệt, từ chối, hủy (bookings/services.py): BR-08, BR-09, BR-10, TC-08 đến TC-10, TC-13, TC-14."""

import threading
from concurrent.futures import ThreadPoolExecutor
from itertools import product

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase

from accounts.models import User
from resources.models import Resource

from . import services
from .models import AuditLog, Booking
from .services import (
    ALLOWED_TRANSITIONS,
    BookingRuleError,
    approve_booking,
    cancel_booking,
    create_booking,
    pending_for,
    reject_booking,
)
from .test_services import NOW, add_weekday_hours, at

S = Booking.Status


def make_users():
    make = User.objects.create_user
    return {
        "owner": make("nv", password="x-thu-nghiem-1"),
        "other": make("nv2", password="x-thu-nghiem-1"),
        "approver": make("duyet1", password="x-thu-nghiem-1", role=User.Role.APPROVER),
        "stranger": make("duyet2", password="x-thu-nghiem-1", role=User.Role.APPROVER),  # không phụ trách phòng
        "admin": make("admin", password="x-thu-nghiem-1", role=User.Role.ADMIN),
    }


class DecisionTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = make_users()
        cls.room = Resource.objects.create(name="Phòng họp A", requires_approval=True)
        cls.room.approvers.add(cls.users["approver"])
        add_weekday_hours(cls.room)

    def pending(self, start=at(9), end=at(10), user=None):
        return create_booking(user or self.users["owner"], self.room, start, end, now=NOW)

    def approved(self, **kwargs):
        booking = self.pending(**kwargs)
        approve_booking(self.users["approver"], booking.pk, now=NOW)
        return booking

    def assert_rule(self, code, func, *args, **kwargs):
        with self.assertRaises(BookingRuleError) as ctx:
            func(*args, **kwargs)
        self.assertEqual(ctx.exception.code, code, ctx.exception.message)
        return ctx.exception


class TransitionTableTests(TestCase):
    def test_table_is_exactly_br09(self):
        self.assertEqual(
            ALLOWED_TRANSITIONS,
            {(S.PENDING, S.APPROVED), (S.PENDING, S.REJECTED), (S.PENDING, S.CANCELLED), (S.APPROVED, S.CANCELLED)},
        )

    def test_rejected_and_cancelled_are_final(self):
        for old, new in product(S, S):
            if old in (S.REJECTED, S.CANCELLED):
                self.assertNotIn((old, new), ALLOWED_TRANSITIONS)


class ApproveTests(DecisionTestCase):
    def test_assigned_approver_approves(self):
        booking = self.pending()
        result = approve_booking(self.users["approver"], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(result.status, S.APPROVED)
        self.assertEqual(booking.status, S.APPROVED)
        self.assertEqual(booking.decided_by, self.users["approver"])
        self.assertEqual(booking.decided_at, NOW)

    def test_admin_approves_any_resource(self):
        booking = self.pending()
        approve_booking(self.users["admin"], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.APPROVED)

    def test_staff_cannot_approve(self):  # TC-08 ở tầng nghiệp vụ
        booking = self.pending()
        for who in ("other", "owner"):
            with self.assertRaises(PermissionDenied):
                approve_booking(self.users[who], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.PENDING)

    def test_approver_of_another_resource_cannot_approve(self):
        booking = self.pending()
        with self.assertRaises(PermissionDenied):
            approve_booking(self.users["stranger"], booking.pk, now=NOW)

    def test_nobody_approves_their_own_booking(self):
        for who, start, end in (("approver", at(9), at(10)), ("admin", at(11), at(12))):
            booking = self.pending(user=self.users[who], start=start, end=end)
            self.assert_rule(services.SELF_APPROVAL, approve_booking, self.users[who], booking.pk, now=NOW)
            booking.refresh_from_db()
            self.assertEqual(booking.status, S.PENDING)

    def test_cannot_approve_twice(self):
        booking = self.approved()
        self.assert_rule(services.INVALID_TRANSITION, approve_booking, self.users["approver"], booking.pk, now=NOW)

    def test_cannot_approve_after_rejection(self):  # TC-13
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "Phòng đang sửa", now=NOW)
        error = self.assert_rule(services.INVALID_TRANSITION, approve_booking, self.users["approver"], booking.pk, now=NOW)
        self.assertIn("Từ chối", error.message)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.REJECTED)

    def test_cannot_approve_cancelled(self):
        booking = self.pending()
        cancel_booking(self.users["owner"], booking.pk, now=NOW)
        self.assert_rule(services.INVALID_TRANSITION, approve_booking, self.users["approver"], booking.pk, now=NOW)

    def test_cannot_approve_after_start_time(self):
        booking = self.pending()
        self.assert_rule(services.TOO_LATE, approve_booking, self.users["approver"], booking.pk, now=booking.start_at)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.PENDING)

    def test_unknown_booking_raises_does_not_exist(self):
        with self.assertRaises(Booking.DoesNotExist):
            approve_booking(self.users["admin"], 999999, now=NOW)


class RejectTests(DecisionTestCase):
    def test_reject_stores_reason_and_who(self):
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "  Phòng đang sửa chữa  ", now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.REJECTED)
        self.assertEqual(booking.decision_reason, "Phòng đang sửa chữa")
        self.assertEqual(booking.decided_by, self.users["approver"])
        self.assertEqual(booking.decided_at, NOW)

    def test_reason_is_required(self):  # TC-14
        booking = self.pending()
        for reason in ("", "   ", None):
            self.assert_rule(services.REASON_REQUIRED, reject_booking, self.users["approver"], booking.pk, reason, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.PENDING)
        self.assertEqual(booking.decision_reason, "")

    def test_staff_and_unassigned_approver_cannot_reject(self):  # TC-08
        booking = self.pending()
        for who in ("other", "owner", "stranger"):
            with self.assertRaises(PermissionDenied):
                reject_booking(self.users[who], booking.pk, "Lý do", now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.PENDING)

    def test_cannot_reject_approved(self):
        booking = self.approved()
        self.assert_rule(services.INVALID_TRANSITION, reject_booking, self.users["approver"], booking.pk, "Lý do", now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.APPROVED)

    def test_cannot_reject_twice(self):
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "Lý do", now=NOW)
        self.assert_rule(services.INVALID_TRANSITION, reject_booking, self.users["admin"], booking.pk, "Lý do khác", now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.decision_reason, "Lý do")

    def test_rejected_slot_can_be_booked_again(self):  # TC-10 với từ chối
        booking = self.pending()
        reject_booking(self.users["approver"], booking.pk, "Lý do", now=NOW)
        again = self.pending(user=self.users["other"])
        self.assertEqual(again.status, S.PENDING)


class CancelTests(DecisionTestCase):
    def test_owner_cancels_pending(self):
        booking = self.pending()
        cancel_booking(self.users["owner"], booking.pk, "Hoãn họp", now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.CANCELLED)
        self.assertEqual(booking.decision_reason, "Hoãn họp")
        self.assertEqual(booking.decided_by, self.users["owner"])

    def test_owner_cancels_approved(self):
        booking = self.approved()
        cancel_booking(self.users["owner"], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.CANCELLED)

    def test_admin_cancels_anyones_booking(self):
        booking = self.approved()
        cancel_booking(self.users["admin"], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.CANCELLED)

    def test_other_staff_cannot_cancel(self):  # TC-09
        booking = self.pending()
        with self.assertRaises(PermissionDenied):
            cancel_booking(self.users["other"], booking.pk, now=NOW)
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.PENDING)

    def test_approver_who_is_not_owner_cannot_cancel(self):
        booking = self.approved()
        for who in ("approver", "stranger"):
            with self.assertRaises(PermissionDenied):
                cancel_booking(self.users[who], booking.pk, now=NOW)

    def test_cannot_cancel_once_started(self):
        booking = self.approved()
        self.assert_rule(services.TOO_LATE, cancel_booking, self.users["owner"], booking.pk, now=booking.start_at)
        self.assert_rule(services.TOO_LATE, cancel_booking, self.users["admin"], booking.pk, now=at(9, 30))
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.APPROVED)

    def test_can_cancel_one_minute_before_start(self):
        booking = self.approved()
        cancel_booking(self.users["owner"], booking.pk, now=at(8, 59))
        booking.refresh_from_db()
        self.assertEqual(booking.status, S.CANCELLED)

    def test_cannot_cancel_twice_or_after_rejection(self):
        first = self.pending()
        cancel_booking(self.users["owner"], first.pk, now=NOW)
        self.assert_rule(services.INVALID_TRANSITION, cancel_booking, self.users["owner"], first.pk, now=NOW)
        second = self.pending()
        reject_booking(self.users["approver"], second.pk, "Lý do", now=NOW)
        self.assert_rule(services.INVALID_TRANSITION, cancel_booking, self.users["owner"], second.pk, now=NOW)

    def test_cancel_then_rebook_same_slot(self):  # TC-10
        booking = self.approved()
        cancel_booking(self.users["owner"], booking.pk, now=NOW)
        again = self.pending(user=self.users["other"])
        self.assertEqual(again.start_at, booking.start_at)
        self.assertEqual(again.status, S.PENDING)

    def test_cancel_frees_quota(self):
        from django.conf import settings

        for hour in range(settings.BOOKING_MAX_ACTIVE_PER_USER):
            booking = self.pending(start=at(8 + hour), end=at(9 + hour))
        self.assert_rule(
            services.QUOTA, create_booking, self.users["owner"], self.room, at(14), at(15), now=NOW
        )
        cancel_booking(self.users["owner"], booking.pk, now=NOW)
        create_booking(self.users["owner"], self.room, at(14), at(15), now=NOW)


class PendingQueueTests(DecisionTestCase):
    def test_assigned_approver_sees_only_pending_of_own_resources(self):
        other_room = Resource.objects.create(name="Phòng họp B", requires_approval=True)
        add_weekday_hours(other_room)
        mine = self.pending()
        create_booking(self.users["owner"], other_room, at(9), at(10), now=NOW)  # không phụ trách
        approved = self.pending(start=at(11), end=at(12))
        approve_booking(self.users["approver"], approved.pk, now=NOW)
        self.assertEqual([b.pk for b in pending_for(self.users["approver"], now=NOW)], [mine.pk])

    def test_admin_sees_all_pending(self):
        other_room = Resource.objects.create(name="Phòng họp B", requires_approval=True)
        add_weekday_hours(other_room)
        self.pending()
        create_booking(self.users["owner"], other_room, at(9), at(10), now=NOW)
        self.assertEqual(pending_for(self.users["admin"], now=NOW).count(), 2)

    def test_staff_and_unassigned_approver_see_nothing(self):
        self.pending()
        for who in ("owner", "other", "stranger"):
            self.assertEqual(pending_for(self.users[who], now=NOW).count(), 0, who)

    def test_ended_pending_booking_is_not_queued(self):
        booking = self.pending()
        self.assertEqual(pending_for(self.users["approver"], now=booking.end_at).count(), 0)

    def test_ordered_by_start_time(self):
        late = self.pending(start=at(14), end=at(15))
        early = self.pending(start=at(9), end=at(10))
        for who in ("admin", "approver"):
            self.assertEqual([b.pk for b in pending_for(self.users[who], now=NOW)], [early.pk, late.pk], who)


class ConcurrentDecisionTests(TransactionTestCase):
    """Hai người cùng xử lý một lượt đặt: đúng một người thành công, trạng thái cuối nhất quán."""

    def setUp(self):
        self.users = make_users()
        self.room = Resource.objects.create(name="Phòng họp A", requires_approval=True)
        self.room.approvers.add(self.users["approver"])
        add_weekday_hours(self.room)
        self.booking = create_booking(self.users["owner"], self.room, at(9), at(10), now=NOW)

    def race(self, *actions):
        barrier = threading.Barrier(len(actions))

        def run(action):
            try:
                barrier.wait(timeout=10)
                action()
                return "ok"
            except BookingRuleError as error:
                return error.code
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            return list(pool.map(run, actions))

    def test_approve_and_reject_at_the_same_time(self):
        approver, pk = self.users["approver"], self.booking.pk
        outcomes = self.race(
            lambda: approve_booking(approver, pk, now=NOW),
            lambda: reject_booking(approver, pk, "Lý do", now=NOW),
        )
        self.assertEqual(sorted(outcomes), sorted(["ok", services.INVALID_TRANSITION]), outcomes)
        self.booking.refresh_from_db()
        winner_is_approve = outcomes[0] == "ok"
        self.assertEqual(self.booking.status, S.APPROVED if winner_is_approve else S.REJECTED)
        self.assertEqual(bool(self.booking.decision_reason), not winner_is_approve)

    def test_two_approvers_approve_at_the_same_time(self):
        pk = self.booking.pk
        outcomes = self.race(
            lambda: approve_booking(self.users["approver"], pk, now=NOW),
            lambda: approve_booking(self.users["admin"], pk, now=NOW),
        )
        self.assertEqual(sorted(outcomes), sorted(["ok", services.INVALID_TRANSITION]), outcomes)

    def test_approve_and_cancel_at_the_same_time(self):
        pk = self.booking.pk
        outcomes = self.race(
            lambda: approve_booking(self.users["approver"], pk, now=NOW),
            lambda: cancel_booking(self.users["owner"], pk, now=NOW),
        )
        # Hai thứ tự đều hợp lệ: duyệt rồi hủy (cả hai thành công), hoặc hủy trước rồi duyệt bị từ chối.
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, S.CANCELLED, outcomes)
        self.assertIn(outcomes, (["ok", "ok"], [services.INVALID_TRANSITION, "ok"]))


class ConcurrentCreateByDifferentUsersTests(TransactionTestCase):
    """Nhiều người khác nhau đặt chồng giờ cùng lúc: đúng một người thành công, không ai gặp lỗi 500.

    Người dùng khác nhau không chung khóa dòng người dùng, nên cuộc đua rơi vào ràng buộc loại trừ của
    PostgreSQL, nơi từng xảy ra deadlock (khoảng 3% lượt đặt trong thử nghiệm áp lực).
    """

    THREADS = 8
    ROUNDS = 20

    def test_no_crash_and_exactly_one_winner_per_round(self):
        room = Resource.objects.create(name="Phòng họp A", requires_approval=False)
        add_weekday_hours(room)
        users = [User.objects.create_user(f"u{i}", password="x-thu-nghiem-1") for i in range(self.THREADS)]
        for round_number in range(self.ROUNDS):
            AuditLog.objects.all().delete()  # nhật ký giữ khóa ngoại tới lượt đặt
            Booking.objects.all().delete()
            barrier = threading.Barrier(self.THREADS)

            def attempt(index):
                try:
                    barrier.wait(timeout=10)
                    start = at(9, 15 * (index % 4))  # các khung lệch nhau nhưng đều giao nhau
                    create_booking(users[index], room, start, start.replace(hour=start.hour + 1), now=NOW)
                    return "ok"
                except BookingRuleError as error:
                    return error.code
                finally:
                    connection.close()

            with ThreadPoolExecutor(max_workers=self.THREADS) as pool:
                outcomes = list(pool.map(attempt, range(self.THREADS)))
            self.assertEqual(outcomes.count("ok"), 1, (round_number, outcomes))
            self.assertEqual(outcomes.count(services.OVERLAP), self.THREADS - 1, (round_number, outcomes))
            self.assertEqual(Booking.objects.count(), 1)
            self.assertEqual(AuditLog.objects.count(), 1, round_number)  # người thua không để lại nhật ký

    def test_booking_waits_while_the_resource_row_is_locked(self):
        """Khóa dòng tài nguyên là thứ giữ cho các lượt đặt cùng tài nguyên xếp hàng thay vì va nhau ở CSDL."""
        room = Resource.objects.create(name="Phòng họp A", requires_approval=False)
        add_weekday_hours(room)
        user = User.objects.create_user("u", password="x-thu-nghiem-1")
        finished = threading.Event()
        errors = []

        def book():
            try:
                create_booking(user, room, at(9), at(10), now=NOW)
            except Exception as error:  # noqa: BLE001 - báo lại cho luồng chính
                errors.append(error)
            finally:
                finished.set()
                connection.close()

        worker = threading.Thread(target=book)
        with transaction.atomic():
            # no_key: không xung đột với khóa chia sẻ mà khóa ngoại tự lấy, nên chỉ chặn nếu code có khóa dòng này.
            Resource.objects.select_for_update(no_key=True).get(pk=room.pk)  # giữ khóa
            worker.start()
            self.assertFalse(finished.wait(timeout=0.8), "đặt lịch không chờ khóa tài nguyên")
        worker.join(timeout=10)  # khóa đã nhả
        self.assertTrue(finished.is_set())
        self.assertEqual(errors, [])
        self.assertEqual(Booking.objects.count(), 1)
