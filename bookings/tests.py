import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import IntegrityError, OperationalError, connection, transaction
from django.test import TestCase, TransactionTestCase

from accounts.models import User
from resources.models import Resource

from .models import Booking

VN = ZoneInfo("Asia/Ho_Chi_Minh")


def at(hour, minute=0, day=14):
    """Thời điểm theo giờ Việt Nam trong tháng 12/2026 (cơ sở dữ liệu lưu UTC)."""
    return datetime(2026, 12, day, hour, minute, tzinfo=VN)


def book(resource, user, start, end, status=Booking.Status.APPROVED):
    return Booking.objects.create(resource=resource, user=user, start_at=start, end_at=end, status=status)


class OverlapConstraintTests(TestCase):
    """Ràng buộc loại trừ ở cơ sở dữ liệu (ADR-03, BR-01 đến BR-03)."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        cls.room_a = Resource.objects.create(name="Phòng A")
        cls.room_b = Resource.objects.create(name="Phòng B")

    def setUp(self):
        self.existing = book(self.room_a, self.user, at(9), at(10))

    def assert_rejected(self, resource, start, end, status=Booking.Status.PENDING):
        # atomic() để lỗi tầng cơ sở dữ liệu không làm hỏng giao dịch của test.
        with self.assertRaises(IntegrityError), transaction.atomic():
            book(resource, self.user, start, end, status)

    def test_partial_overlap_is_rejected(self):  # TC-02
        self.assert_rejected(self.room_a, at(9, 30), at(10, 30))

    def test_identical_slot_is_rejected(self):
        self.assert_rejected(self.room_a, at(9), at(10))

    def test_booking_inside_existing_is_rejected(self):
        self.assert_rejected(self.room_a, at(9, 15), at(9, 45))

    def test_booking_containing_existing_is_rejected(self):
        self.assert_rejected(self.room_a, at(8), at(11))

    def test_adjacent_after_is_allowed(self):  # TC-03: khoảng nửa mở [)
        book(self.room_a, self.user, at(10), at(11))

    def test_adjacent_before_is_allowed(self):
        book(self.room_a, self.user, at(8), at(9))

    def test_same_time_on_another_resource_is_allowed(self):
        book(self.room_b, self.user, at(9), at(10))

    def test_cancelled_booking_frees_the_slot(self):  # TC-10, BR-03
        self.existing.status = Booking.Status.CANCELLED
        self.existing.save()
        book(self.room_a, self.user, at(9), at(10))

    def test_rejected_booking_frees_the_slot(self):
        self.existing.status = Booking.Status.REJECTED
        self.existing.save()
        book(self.room_a, self.user, at(9), at(10))

    def test_pending_booking_also_holds_the_slot(self):  # ADR-08
        pending = book(self.room_b, self.user, at(14), at(15), Booking.Status.PENDING)
        self.assertTrue(pending.occupies_slot)
        self.assert_rejected(self.room_b, at(14, 30), at(15, 30))

    def test_inactive_row_does_not_block_and_is_not_blocked(self):
        cancelled = book(self.room_a, self.user, at(9), at(10), Booking.Status.CANCELLED)
        self.assertFalse(cancelled.occupies_slot)

    def test_reactivating_into_an_occupied_slot_is_rejected(self):
        """Không thể 'sống lại' một lượt đã hủy nếu khung giờ đã bị người khác đặt."""
        old = book(self.room_a, self.user, at(9), at(10), Booking.Status.CANCELLED)
        with self.assertRaises(IntegrityError), transaction.atomic():
            old.status = Booking.Status.APPROVED
            old.save()

    def test_end_must_be_after_start(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            book(self.room_b, self.user, at(12), at(12))
        with self.assertRaises(IntegrityError), transaction.atomic():
            book(self.room_b, self.user, at(13), at(12))


class TimezoneStorageTests(TestCase):
    """BR-13: cơ sở dữ liệu lưu UTC, giờ Việt Nam chỉ là cách hiển thị (TC-12)."""

    def test_midnight_vietnam_is_stored_as_previous_day_utc(self):
        user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        room = Resource.objects.create(name="Phòng A")
        booking = book(room, user, at(0, 30, day=15), at(1, 30, day=15))
        booking.refresh_from_db()
        # 00:30 ngày 15/12 giờ Việt Nam (UTC+7) là 17:30 ngày 14/12 UTC.
        self.assertEqual(booking.start_at.utcoffset(), timedelta(0))
        self.assertEqual((booking.start_at.month, booking.start_at.day, booking.start_at.hour), (12, 14, 17))
        self.assertEqual(booking.start_at, at(0, 30, day=15))


class ConcurrentBookingTests(TransactionTestCase):
    """TC-04 / NFR-01: nhiều người đặt cùng lúc, đúng một người thành công.

    Dùng TransactionTestCase vì cần giao dịch thật được commit giữa các luồng.
    Mỗi luồng có kết nối cơ sở dữ liệu riêng, nên đây là đua nhau thật ở PostgreSQL.
    """

    THREADS = 8

    def test_only_one_of_many_simultaneous_bookings_succeeds(self):
        user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        room = Resource.objects.create(name="Phòng A")
        barrier = threading.Barrier(self.THREADS)

        def try_book(index):
            outcome = "ok"
            try:
                barrier.wait(timeout=10)
                # Các khung giờ khác nhau nhưng đều giao nhau (cùng chứa 09:50–10:00).
                start = at(9, index * 5)
                book(room, user, start, start + timedelta(hours=1), Booking.Status.PENDING)
            except IntegrityError:
                outcome = "conflict"
            except OperationalError as error:
                # PostgreSQL có thể hủy một bên vì deadlock khi kiểm ràng buộc loại trừ; cũng là từ chối hợp lệ.
                if getattr(error.__cause__, "sqlstate", None) != "40P01":
                    raise
                outcome = "conflict"
            finally:
                connection.close()  # mỗi luồng tự đóng kết nối của nó
            return outcome

        with ThreadPoolExecutor(max_workers=self.THREADS) as pool:
            outcomes = list(pool.map(try_book, range(self.THREADS)))

        self.assertEqual(outcomes.count("ok"), 1, outcomes)
        self.assertEqual(outcomes.count("conflict"), self.THREADS - 1, outcomes)
        self.assertEqual(Booking.objects.count(), 1)
