"""Test tầng nghiệp vụ đặt lịch (bookings/services.py): BR-01 đến BR-07, BR-11, TC-01 đến TC-07, TC-10."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time
from unittest import mock

from django.db import connection
from django.test import TestCase, TransactionTestCase
from zoneinfo import ZoneInfo

from accounts.models import User
from resources.models import OpeningHours, Resource

from . import services
from .models import Booking
from .services import BookingRuleError, create_booking

VN = ZoneInfo("Asia/Ho_Chi_Minh")
NOW = datetime(2026, 12, 7, 9, 0, tzinfo=VN)  # thứ Hai 07/12/2026, 09:00


def at(hour, minute=0, day=14, month=12, year=2026):
    """Thời điểm theo giờ Việt Nam. 14/12/2026 là thứ Hai, 19/12 là thứ Bảy."""
    return datetime(year, month, day, hour, minute, tzinfo=VN)


def add_weekday_hours(resource):
    for weekday in range(5):  # thứ Hai đến thứ Sáu, 08:00–18:00
        OpeningHours.objects.create(resource=resource, weekday=weekday, open_time=time(8), close_time=time(18))


class BookingServiceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        cls.room = Resource.objects.create(name="Phòng họp A", requires_approval=True)
        add_weekday_hours(cls.room)

    def make(self, start, end, resource=None, user=None, purpose=""):
        return create_booking(user or self.user, resource or self.room, start, end, purpose, now=NOW)

    def assert_rule(self, code, start, end, **kwargs):
        before = Booking.objects.count()
        with self.assertRaises(BookingRuleError) as ctx:
            self.make(start, end, **kwargs)
        self.assertEqual(ctx.exception.code, code, ctx.exception.message)
        self.assertEqual(Booking.objects.count(), before, "Lượt bị từ chối không được lưu")
        return ctx.exception


class CreateBookingTests(BookingServiceTestCase):
    def test_valid_booking_waits_for_approval(self):  # TC-01
        booking = self.make(at(9), at(10), purpose="Họp nhóm")
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.user, self.user)
        self.assertEqual(booking.purpose, "Họp nhóm")

    def test_resource_without_approval_is_approved_immediately(self):  # BR-11
        projector = Resource.objects.create(name="Máy chiếu", requires_approval=False)
        add_weekday_hours(projector)
        booking = self.make(at(9), at(10), resource=projector)
        self.assertEqual(booking.status, Booking.Status.APPROVED)

    def test_adjacent_bookings_are_allowed(self):  # TC-03
        self.make(at(9), at(10))
        self.make(at(10), at(11))
        self.make(at(8), at(9))
        self.assertEqual(Booking.objects.count(), 3)

    def test_overlap_is_rejected_with_the_conflicting_slot_in_message(self):  # TC-02
        self.make(at(9), at(10))
        other = User.objects.create_user("nv2", password="x-thu-nghiem-1")
        error = self.assert_rule(services.OVERLAP, at(9, 30), at(10, 30), user=other)
        self.assertIn("09:00–10:00 ngày 14/12/2026", error.message)

    def test_cancelled_slot_can_be_booked_again(self):  # TC-10
        first = self.make(at(9), at(10))
        first.status = Booking.Status.CANCELLED
        first.save()
        again = self.make(at(9), at(10))
        self.assertEqual(again.status, Booking.Status.PENDING)

    def test_inactive_resource_is_rejected(self):
        self.room.is_active = False
        self.room.save()
        self.assert_rule(services.RESOURCE_INACTIVE, at(9), at(10))


class TimeShapeRuleTests(BookingServiceTestCase):
    def test_end_must_be_after_start(self):
        self.assert_rule(services.END_BEFORE_START, at(10), at(9))
        self.assert_rule(services.END_BEFORE_START, at(10), at(10))

    def test_naive_datetime_is_rejected(self):
        self.assert_rule(services.NOT_AWARE, datetime(2026, 12, 14, 9), datetime(2026, 12, 14, 10))

    def test_times_must_follow_the_step(self):  # BR-05
        error = self.assert_rule(services.NOT_ALIGNED, at(9, 10), at(10))
        self.assertIn("15 phút", error.message)
        self.assert_rule(services.NOT_ALIGNED, at(9), at(10, 5))

    def test_duration_limits(self):  # TC-07
        self.assert_rule(services.TOO_SHORT, at(9), at(9, 15))
        self.make(at(9), at(9, 30))  # đúng tối thiểu 30 phút
        self.assert_rule(services.TOO_LONG, at(13), at(17, 15))
        self.make(at(13), at(17))  # đúng tối đa 4 giờ

    def test_past_is_rejected(self):  # TC-06
        self.assert_rule(services.IN_PAST, at(9, day=6), at(10, day=6))
        self.assert_rule(services.IN_PAST, at(8, day=7), at(9, day=7))

    def test_starting_exactly_now_is_allowed(self):
        self.assertEqual(self.make(at(9, day=7), at(10, day=7)).status, Booking.Status.PENDING)

    def test_too_far_ahead_is_rejected_but_exactly_30_days_is_allowed(self):  # TC-06, BR-06
        self.assert_rule(services.TOO_FAR, at(9, day=11, month=1, year=2027), at(10, day=11, month=1, year=2027))
        self.make(at(9, day=6, month=1, year=2027), at(10, day=6, month=1, year=2027))


class OpeningHoursRuleTests(BookingServiceTestCase):
    def test_before_opening_is_rejected(self):  # TC-05
        error = self.assert_rule(services.OUTSIDE_HOURS, at(7, 45), at(8, 45))
        self.assertIn("08:00–18:00", error.message)

    def test_after_closing_is_rejected(self):
        self.assert_rule(services.OUTSIDE_HOURS, at(17, 30), at(18, 30))

    def test_ending_exactly_at_closing_is_allowed(self):
        self.make(at(17), at(18))

    def test_closed_day_is_rejected(self):  # thứ Bảy 19/12
        error = self.assert_rule(services.OUTSIDE_HOURS, at(10, day=19), at(11, day=19))
        self.assertIn("không mở cửa", error.message)

    def test_crossing_midnight_is_rejected(self):  # TC-05, TC-12
        self.assert_rule(services.OUTSIDE_HOURS, at(23, 30), at(0, 30, day=15))


class QuotaTests(BookingServiceTestCase):
    def book_five(self):
        return [self.make(at(9, day=day), at(10, day=day)) for day in (8, 9, 10, 11, 14)]

    def test_sixth_active_booking_is_rejected(self):  # TC-07, BR-07
        self.book_five()
        self.assert_rule(services.QUOTA, at(9, day=15), at(10, day=15))

    def test_cancelled_bookings_do_not_count(self):
        first, *_ = self.book_five()
        first.status = Booking.Status.CANCELLED
        first.save()
        self.make(at(9, day=15), at(10, day=15))

    def test_finished_bookings_do_not_count(self):
        # Lượt đã kết thúc trước thời điểm hiện tại (tạo thẳng bằng ORM để vượt kiểm tra quá khứ).
        Booking.objects.create(
            resource=self.room, user=self.user, start_at=at(9, day=1), end_at=at(10, day=1), status="APPROVED"
        )
        for day in (8, 9, 10, 11):
            self.make(at(9, day=day), at(10, day=day))
        self.make(at(9, day=14), at(10, day=14))  # lượt thứ 5 đang hoạt động vẫn được

    def test_overlap_is_reported_before_quota(self):
        """Người đã đạt hạn mức mà đặt trùng giờ thì được báo trùng lịch, thông tin hữu ích hơn."""
        self.book_five()
        self.assert_rule(services.OVERLAP, at(9, 30, day=14), at(10, 30, day=14))

    def test_quota_is_per_user(self):
        self.book_five()
        other = User.objects.create_user("nv2", password="x-thu-nghiem-1")
        self.make(at(9, day=15), at(10, day=15), user=other)


class RaceSafetyNetTests(BookingServiceTestCase):
    def test_integrity_error_is_translated_to_overlap(self):
        """Nếu có người ghi chen sau bước kiểm tra, ràng buộc CSDL chặn và lỗi vẫn dễ hiểu."""
        existing = self.make(at(9), at(10))
        other = User.objects.create_user("nv2", password="x-thu-nghiem-1")
        # Lần gọi đầu (kiểm tra trước) "không thấy" lượt trùng, như khi bị đua; lần sau thấy.
        with mock.patch.object(services, "_find_conflict", side_effect=[None, existing]):
            with self.assertRaises(BookingRuleError) as ctx:
                create_booking(other, self.room, at(9, 30), at(10, 30), now=NOW)
        self.assertEqual(ctx.exception.code, services.OVERLAP)
        self.assertIn("09:00–10:00", ctx.exception.message)
        self.assertEqual(Booking.objects.count(), 1)


class ConcurrentServiceTests(TransactionTestCase):
    """TC-04 ở tầng nghiệp vụ: nhiều người đặt cùng một khung giờ, đúng một người thành công."""

    THREADS = 8

    def test_only_one_user_wins_the_slot(self):
        room = Resource.objects.create(name="Phòng họp A")
        add_weekday_hours(room)
        users = [User.objects.create_user(f"nv{i}", password="x-thu-nghiem-1") for i in range(self.THREADS)]
        barrier = threading.Barrier(self.THREADS)

        def attempt(user):
            try:
                barrier.wait(timeout=10)
                create_booking(user, room, at(9), at(10), now=NOW)
                return "ok"
            except BookingRuleError as error:
                return error.code
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=self.THREADS) as pool:
            outcomes = list(pool.map(attempt, users))

        self.assertEqual(outcomes.count("ok"), 1, outcomes)
        self.assertEqual(outcomes.count(services.OVERLAP), self.THREADS - 1, outcomes)
        self.assertEqual(Booking.objects.count(), 1)


class DeadlockRetryTests(TestCase):
    """PostgreSQL có thể hủy một giao dịch vì deadlock khi hai người đặt chồng giờ cùng lúc. Người dùng không được thấy lỗi 500."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        cls.other = User.objects.create_user("nv2", password="x-thu-nghiem-1")
        cls.room = Resource.objects.create(name="Phòng họp A", requires_approval=False)
        add_weekday_hours(cls.room)

    @staticmethod
    def deadlock():
        from django.db import OperationalError

        class FakePostgresDeadlock(Exception):
            sqlstate = "40P01"  # giống psycopg.errors.DeadlockDetected

        error = OperationalError("deadlock detected")
        error.__cause__ = FakePostgresDeadlock()
        return error

    def flaky_create(self, failures, error=None):
        """Giả lập `Booking.objects.create` thất bại `failures` lần đầu rồi chạy thật."""
        real_create = Booking.objects.create
        calls = []

        def create(**kwargs):
            calls.append(kwargs)
            if len(calls) <= failures:
                raise error or self.deadlock()
            return real_create(**kwargs)

        return mock.patch.object(Booking.objects, "create", side_effect=create), calls

    def test_retries_after_deadlock_and_succeeds(self):
        patcher, calls = self.flaky_create(failures=1)
        with patcher:
            booking = create_booking(self.user, self.room, at(9), at(10), now=NOW)
        self.assertEqual(len(calls), 2)
        self.assertEqual(Booking.objects.get(), booking)

    def test_deadlock_loser_gets_friendly_overlap_error_not_a_crash(self):
        winner = Booking.objects.create(
            resource=self.room, user=self.other, start_at=at(9), end_at=at(10), status=Booking.Status.APPROVED
        )
        # Lần thử đầu: lúc kiểm trước chưa thấy lượt của người thắng, ghi thì bị deadlock.
        # Lần thử sau: thấy lượt đã được ghi.
        patcher, calls = self.flaky_create(failures=1)
        with mock.patch("bookings.services._find_conflict", side_effect=[None, winner]), patcher:
            with self.assertRaises(BookingRuleError) as ctx:
                create_booking(self.user, self.room, at(9, 30), at(10, 30), now=NOW)
        self.assertEqual(ctx.exception.code, "OVERLAP")
        self.assertEqual(len(calls), 1)
        self.assertEqual(Booking.objects.count(), 1)

    def test_gives_up_after_three_attempts(self):
        from django.db import OperationalError

        patcher, calls = self.flaky_create(failures=99)
        with patcher, self.assertRaises(OperationalError):
            create_booking(self.user, self.room, at(9), at(10), now=NOW)
        self.assertEqual(len(calls), 3)

    def test_other_database_errors_are_not_retried(self):
        from django.db import OperationalError

        patcher, calls = self.flaky_create(failures=99, error=OperationalError("connection lost"))
        with patcher, self.assertRaises(OperationalError):
            create_booking(self.user, self.room, at(9), at(10), now=NOW)
        self.assertEqual(len(calls), 1)
