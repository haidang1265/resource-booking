"""Test đặt lặp hàng tuần (US-10, BR-12, BR-17, TC-11)."""

import threading
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from django.core import mail
from django.db import OperationalError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from accounts.models import User
from resources.models import OpeningHours, Resource

from . import services
from .models import AuditLog, Booking, BookingSeries
from .notifications import send_decision_email
from .services import (
    BAD_SERIES,
    OVERLAP,
    QUOTA,
    SERIES_REJECTED,
    BookingRuleError,
    SeriesRuleError,
    approve_booking,
    cancel_booking,
    create_booking,
    create_series,
)
from .test_decisions import make_users
from .test_services import NOW, add_weekday_hours, at

S = Booking.Status


class SeriesTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = make_users()
        cls.room = Resource.objects.create(name="Phòng họp A", requires_approval=True)
        cls.room.approvers.add(cls.users["approver"])
        add_weekday_hours(cls.room)
        cls.free = Resource.objects.create(name="Máy chiếu", requires_approval=False)
        add_weekday_hours(cls.free)

    def series(self, weeks=3, start=at(9), end=at(10), user="owner", resource=None, purpose="Họp nhóm"):
        return create_series(self.users[user], resource or self.room, start, end, purpose, weeks, now=NOW)

    def rejected(self, **kwargs):
        with self.assertRaises(SeriesRuleError) as raised:
            self.series(**kwargs)
        return raised.exception

    def assert_nothing_created(self):
        self.assertEqual((Booking.objects.count(), BookingSeries.objects.count(), AuditLog.objects.count()), (0, 0, 0))


class CreateSeriesTests(SeriesTestCase):
    def test_creates_one_booking_per_week_same_time_and_weekday(self):
        bookings = self.series(weeks=3)
        self.assertEqual(
            [(b.start_at, b.end_at) for b in bookings],
            [(at(9, day=14), at(10, day=14)), (at(9, day=21), at(10, day=21)), (at(9, day=28), at(10, day=28))],
        )
        self.assertEqual([b.series_index for b in bookings], [1, 2, 3])
        self.assertEqual({b.series_id for b in bookings}, {BookingSeries.objects.get().pk})
        self.assertEqual(BookingSeries.objects.get().occurrences, 3)

    def test_every_booking_carries_purpose_owner_and_pending_status(self):
        for booking in self.series(weeks=2):
            self.assertEqual((booking.user, booking.resource, booking.purpose, booking.status),
                             (self.users["owner"], self.room, "Họp nhóm", S.PENDING))

    def test_auto_approved_resource_approves_every_occurrence(self):
        bookings = self.series(weeks=3, resource=self.free)
        self.assertEqual({b.status for b in bookings}, {S.APPROVED})

    def test_stored_in_utc_and_local_time_stays_put_across_month_and_year_end(self):
        created = self.series(weeks=4, start=at(8), end=at(9))  # 08:00 giờ Việt Nam
        stored = [Booking.objects.get(pk=b.pk).start_at for b in created]  # đọc lại từ CSDL: UTC
        self.assertEqual([(d.hour, d.minute) for d in stored], [(1, 0)] * 4)  # 08:00 VN = 01:00 UTC
        local = [d.astimezone(at(0).tzinfo) for d in stored]
        self.assertEqual({(d.hour, d.weekday()) for d in local}, {(8, 0)})
        self.assertEqual([(d.month, d.day) for d in local], [(12, 14), (12, 21), (12, 28), (1, 4)])

    def test_each_occurrence_is_logged_once(self):
        bookings = self.series(weeks=3)
        logs = AuditLog.objects.order_by("id")
        self.assertEqual([log.booking_id for log in logs], [b.pk for b in bookings])
        self.assertEqual({(log.from_status, log.to_status, log.actor) for log in logs},
                         {("", S.PENDING, self.users["owner"])})

    def test_boundaries_two_and_max_weeks_are_accepted(self):
        self.assertEqual(len(self.series(weeks=2)), 2)
        self.assertEqual(len(self.series(weeks=4, start=at(11), end=at(12), user="other")), 4)  # buổi cuối 04/01 còn trong 30 ngày

    def test_five_weeks_is_allowed_when_the_last_one_is_still_inside_the_advance_window(self):
        bookings = self.series(weeks=5, start=at(9, day=8), end=at(10, day=8))  # 08/12 ... 05/01, trong 30 ngày
        self.assertEqual(len(bookings), 5)
        self.assertEqual(BookingSeries.objects.get().occurrences, 5)

    def test_back_to_back_neighbour_is_not_a_conflict(self):
        create_booking(self.users["other"], self.room, at(10, day=21), at(11, day=21), now=NOW)  # liền kề buổi 2
        create_booking(self.users["other"], self.room, at(8, day=28), at(9, day=28), now=NOW)  # liền kề buổi 3
        self.assertEqual(len(self.series(weeks=3)), 3)

    def test_rejected_and_cancelled_bookings_do_not_block(self):
        blocker = create_booking(self.users["other"], self.room, at(9, day=21), at(10, day=21), now=NOW)
        cancel_booking(self.users["other"], blocker.pk, now=NOW)
        self.assertEqual(len(self.series(weeks=3)), 3)


class SeriesAllOrNothingTests(SeriesTestCase):
    def test_one_conflict_rejects_the_whole_series_and_names_that_occurrence(self):
        create_booking(self.users["other"], self.room, at(9, 30, day=21), at(10, 30, day=21), now=NOW)
        before = (Booking.objects.count(), AuditLog.objects.count())
        error = self.rejected(weeks=3)
        self.assertEqual(error.code, SERIES_REJECTED)
        self.assertEqual([(s, e) for s, e, _ in error.failures], [(at(9, day=21), at(10, day=21))])
        self.assertIn("Thứ Hai 09:00–10:00 ngày 21/12/2026", error.lines[0])
        self.assertIn("09:30–10:30 ngày 21/12/2026", error.lines[0])  # nêu cả lượt gây trùng
        self.assertIn("1 buổi không hợp lệ", error.message)
        self.assertIn("Chưa có buổi nào được tạo", error.message)
        self.assertEqual((Booking.objects.count(), AuditLog.objects.count()), (before[0], before[1]))
        self.assertFalse(BookingSeries.objects.exists())

    def test_all_conflicting_occurrences_are_listed_not_just_the_first(self):
        create_booking(self.users["other"], self.room, at(9, day=14), at(10, day=14), now=NOW)
        create_booking(self.users["other"], self.room, at(9, day=28), at(10, day=28), now=NOW)
        error = self.rejected(weeks=3)
        self.assertEqual([s.day for s, _, _ in error.failures], [14, 28])
        self.assertEqual(len(error.lines), 2)
        self.assertIn("2 buổi không hợp lệ", error.message)

    def test_conflict_on_the_last_occurrence_still_rejects_all(self):
        create_booking(self.users["other"], self.room, at(9, day=28), at(10, day=28), now=NOW)
        self.rejected(weeks=3)
        self.assertEqual(Booking.objects.filter(user=self.users["owner"]).count(), 0)

    def test_series_conflicting_with_own_other_booking_is_rejected_too(self):
        create_booking(self.users["owner"], self.room, at(9, day=21), at(10, day=21), now=NOW)
        self.rejected(weeks=3)

    def test_too_far_occurrence_is_named_and_nothing_is_created(self):
        error = self.rejected(weeks=5)  # buổi 5 rơi vào 11/01/2027, quá 30 ngày kể từ 07/12/2026
        self.assertEqual([s.date().isoformat() for s, _, _ in error.failures], ["2027-01-11"])
        self.assertIn("tối đa 30 ngày", error.failures[0][2])
        self.assertEqual(Booking.objects.count(), 0)

    def test_first_occurrence_in_the_past_is_named_and_later_ones_are_fine(self):
        error = self.rejected(weeks=3, start=at(8, day=7), end=at(9, day=7))  # 08:00 07/12 đã qua so với NOW 09:00
        self.assertEqual([s.day for s, _, _ in error.failures], [7])
        self.assertIn("thời điểm đã qua", error.failures[0][2])
        self.assertEqual(Booking.objects.count(), 0)

    def test_shape_error_shared_by_every_occurrence_is_reported_once_as_a_plain_error(self):
        with self.assertRaises(BookingRuleError) as raised:
            self.series(weeks=3, start=at(9, 5), end=at(10, 5))  # không tròn bước 15 phút
        self.assertNotIsInstance(raised.exception, SeriesRuleError)
        self.assertEqual(raised.exception.code, services.NOT_ALIGNED)
        self.assertEqual(Booking.objects.count(), 0)

    def test_weekend_series_is_a_plain_outside_hours_error(self):
        with self.assertRaises(BookingRuleError) as raised:
            self.series(weeks=2, start=at(9, day=19), end=at(10, day=19))  # thứ Bảy
        self.assertEqual(raised.exception.code, services.OUTSIDE_HOURS)

    def test_midway_failure_rolls_back_every_booking_series_and_log(self):
        real_log = services._log
        calls = []

        def flaky(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError("lỗi giữa chừng")
            return real_log(*args, **kwargs)

        with mock.patch("bookings.services._log", side_effect=flaky):
            with self.assertRaises(RuntimeError):
                self.series(weeks=3)
        self.assert_nothing_created()


class SeriesQuotaTests(SeriesTestCase):
    def existing(self, count):
        for i in range(count):
            create_booking(self.users["owner"], self.free, at(8 + i, day=15), at(9 + i, day=15), now=NOW)

    def test_each_occurrence_counts_toward_the_limit(self):
        self.existing(3)
        with self.assertRaises(BookingRuleError) as raised:
            self.series(weeks=3)  # 3 + 3 > 5
        self.assertEqual(raised.exception.code, QUOTA)
        self.assertNotIsInstance(raised.exception, SeriesRuleError)
        self.assertEqual(Booking.objects.count(), 3)
        self.assertFalse(BookingSeries.objects.exists())

    def test_exactly_reaching_the_limit_is_allowed(self):
        self.existing(3)
        self.assertEqual(len(self.series(weeks=2)), 2)  # 3 + 2 = 5
        with self.assertRaises(BookingRuleError):
            create_booking(self.users["owner"], self.room, at(14), at(15), now=NOW)  # lượt thứ 6

    def test_five_week_limit_cannot_be_exceeded_with_a_series_on_top_of_one_booking(self):
        self.existing(1)
        with self.assertRaises(BookingRuleError) as raised:
            self.series(weeks=4, start=at(11), end=at(12))  # 1 + 4 = 5 là vừa đủ
            self.series(weeks=2, start=at(13), end=at(14))  # thêm 2 nữa là 7
        self.assertEqual(raised.exception.code, QUOTA)

    def test_conflicts_are_reported_before_quota(self):
        self.existing(4)
        create_booking(self.users["other"], self.room, at(9, day=21), at(10, day=21), now=NOW)
        error = self.rejected(weeks=3)
        self.assertEqual(error.code, SERIES_REJECTED)


class SeriesLengthTests(SeriesTestCase):
    def test_invalid_lengths_are_rejected(self):
        for weeks in (0, 1, -1, 6, 99, None, "3", 2.5, True):
            with self.assertRaises(BookingRuleError, msg=repr(weeks)) as raised:
                self.series(weeks=weeks)
            self.assertEqual(raised.exception.code, BAD_SERIES, repr(weeks))
        self.assert_nothing_created()

    def test_naive_datetimes_are_rejected(self):
        with self.assertRaises(BookingRuleError) as raised:
            self.series(weeks=2, start=at(9).replace(tzinfo=None), end=at(10).replace(tzinfo=None))
        self.assertEqual(raised.exception.code, services.NOT_AWARE)


class SeriesDeadlockTests(SeriesTestCase):
    def test_deadlock_midway_is_retried_and_leaves_exactly_one_complete_series(self):
        class FakePostgresDeadlock(Exception):
            sqlstate = "40P01"

        error = OperationalError("deadlock detected")
        error.__cause__ = FakePostgresDeadlock()
        real_create = Booking.objects.create
        calls = []

        def create(**kwargs):
            calls.append(1)
            if len(calls) == 2:  # lần thử đầu hỏng ở buổi thứ hai, sau khi buổi đầu đã được tạo
                raise error
            return real_create(**kwargs)

        with mock.patch.object(Booking.objects, "create", side_effect=create):
            bookings = self.series(weeks=3)
        self.assertEqual(len(bookings), 3)
        self.assertEqual((Booking.objects.count(), BookingSeries.objects.count(), AuditLog.objects.count()), (3, 1, 3))

    def test_gives_up_after_the_attempt_limit(self):
        class FakePostgresDeadlock(Exception):
            sqlstate = "40P01"

        error = OperationalError("deadlock detected")
        error.__cause__ = FakePostgresDeadlock()
        with mock.patch.object(Booking.objects, "create", side_effect=error):
            with self.assertRaises(OperationalError):
                self.series(weeks=2)
        self.assertEqual(Booking.objects.count(), 0)


class SeriesDecisionTests(SeriesTestCase):
    def test_occurrences_are_decided_and_cancelled_one_by_one(self):
        first, second, third = self.series(weeks=3)
        approve_booking(self.users["approver"], first.pk, now=NOW)
        cancel_booking(self.users["owner"], third.pk, now=NOW)
        for booking in (first, second, third):
            booking.refresh_from_db()
        self.assertEqual([first.status, second.status, third.status], [S.APPROVED, S.PENDING, S.CANCELLED])
        self.assertEqual(BookingSeries.objects.get().occurrences, 3)  # chuỗi giữ nguyên số buổi đã đặt

    def test_freed_week_can_be_booked_by_someone_else(self):
        _, _, third = self.series(weeks=3)
        cancel_booking(self.users["owner"], third.pk, now=NOW)
        create_booking(self.users["other"], self.room, at(9, day=28), at(10, day=28), now=NOW)

    def test_approving_one_occurrence_emails_only_for_that_occurrence(self):
        owner = self.users["owner"]
        owner.email = "nv@demo.local"
        owner.save()
        first, second, _ = self.series(weeks=3)
        with self.captureOnCommitCallbacks(execute=True):
            approve_booking(self.users["approver"], first.pk, now=NOW)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("14/12/2026", mail.outbox[0].body)
        self.assertFalse(send_decision_email(second.pk))  # buổi 2 vẫn chờ duyệt, chưa có kết quả để báo


class SeriesLockTests(TransactionTestCase):
    def test_series_waits_while_the_resource_row_is_locked(self):
        """Chuỗi cũng phải xếp hàng sau khóa dòng tài nguyên như một lượt đặt đơn, nếu không sẽ va nhau ở CSDL."""
        room = Resource.objects.create(name="Phòng họp A", requires_approval=False)
        add_weekday_hours(room)
        user = User.objects.create_user("u", password="x-thu-nghiem-1")
        finished = threading.Event()
        errors = []

        def book():
            try:
                create_series(user, room, at(9), at(10), "", 3, now=NOW)
            except Exception as error:  # noqa: BLE001 - báo lại cho luồng chính
                errors.append(error)
            finally:
                finished.set()
                connection.close()

        worker = threading.Thread(target=book)
        with transaction.atomic():
            # no_key: không xung đột với khóa chia sẻ mà khóa ngoại tự lấy, nên chỉ chặn nếu code có khóa dòng này.
            Resource.objects.select_for_update(no_key=True).get(pk=room.pk)
            worker.start()
            self.assertFalse(finished.wait(timeout=0.8), "đặt lặp không chờ khóa tài nguyên")
        worker.join(timeout=10)
        self.assertTrue(finished.is_set())
        self.assertEqual(errors, [])
        self.assertEqual(Booking.objects.count(), 3)


class ConcurrentSeriesTests(TransactionTestCase):
    """Hai người đua nhau đặt chồng chuỗi: kết quả luôn là tất cả hoặc không gì cả, không ai thấy lỗi 500."""

    ROUNDS = 12

    def test_series_versus_single_booking_never_leaves_a_partial_series(self):
        room = Resource.objects.create(name="Phòng họp A", requires_approval=False)
        add_weekday_hours(room)
        a = User.objects.create_user("a", password="x-thu-nghiem-1")
        b = User.objects.create_user("b", password="x-thu-nghiem-1")
        for round_number in range(self.ROUNDS):
            AuditLog.objects.all().delete()
            Booking.objects.all().delete()
            BookingSeries.objects.all().delete()
            barrier = threading.Barrier(2)

            def run_series():
                try:
                    barrier.wait(timeout=10)
                    create_series(a, room, at(9), at(10), "", 3, now=NOW)
                    return "ok"
                except BookingRuleError as error:
                    return error.code
                finally:
                    connection.close()

            def run_single():
                try:
                    barrier.wait(timeout=10)
                    create_booking(b, room, at(9, 30, day=28), at(10, 30, day=28), now=NOW)  # chồng buổi 3
                    return "ok"
                except BookingRuleError as error:
                    return error.code
                finally:
                    connection.close()

            with ThreadPoolExecutor(max_workers=2) as pool:
                series_result, single_result = [f.result() for f in (pool.submit(run_series), pool.submit(run_single))]
            mine, theirs = Booking.objects.filter(user=a).count(), Booking.objects.filter(user=b).count()
            self.assertIn((mine, theirs), {(3, 0), (0, 1)}, (round_number, series_result, single_result))
            if (mine, theirs) == (3, 0):
                self.assertEqual((series_result, single_result), ("ok", OVERLAP))
            else:
                self.assertEqual((series_result, single_result), (SERIES_REJECTED, "ok"))
            self.assertEqual(AuditLog.objects.count(), mine + theirs)

    def test_two_identical_series_exactly_one_wins_completely(self):
        room = Resource.objects.create(name="Phòng họp A", requires_approval=False)
        add_weekday_hours(room)
        users = [User.objects.create_user(f"u{i}", password="x-thu-nghiem-1") for i in range(4)]
        for round_number in range(self.ROUNDS):
            AuditLog.objects.all().delete()
            Booking.objects.all().delete()
            BookingSeries.objects.all().delete()
            barrier = threading.Barrier(len(users))

            def attempt(user):
                try:
                    barrier.wait(timeout=10)
                    create_series(user, room, at(9), at(10), "", 3, now=NOW)
                    return "ok"
                except BookingRuleError as error:
                    return error.code
                finally:
                    connection.close()

            with ThreadPoolExecutor(max_workers=len(users)) as pool:
                outcomes = list(pool.map(attempt, users))
            self.assertEqual(sorted(outcomes), sorted(["ok"] + [SERIES_REJECTED] * 3), (round_number, outcomes))
            self.assertEqual((Booking.objects.count(), BookingSeries.objects.count()), (3, 1))
            self.assertEqual(Booking.objects.values("user").distinct().count(), 1)


class SeriesViewTests(SeriesTestCase):
    def setUp(self):
        patcher = mock.patch("django.utils.timezone.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client.force_login(self.users["owner"])
        self.url = reverse("bookings:new")

    def post(self, **extra):
        data = {"resource": self.room.pk, "date": "2026-12-14", "start_time": "09:00", "end_time": "10:00", "purpose": "Họp"}
        data.update(extra)
        return self.client.post(self.url, data)

    def test_form_offers_weeks_field_and_explains_all_or_nothing(self):
        response = self.client.get(self.url, {"resource": self.room.pk})
        self.assertContains(response, 'name="weeks"')
        self.assertContains(response, "không buổi nào được đặt")
        self.assertContains(response, "tối đa 5 buổi")
        self.assertContains(response, "mỗi buổi của chuỗi lặp tính là một lượt")

    def test_posting_weeks_creates_the_series_and_redirects_with_message(self):
        response = self.post(weeks="3")
        self.assertRedirects(response, reverse("bookings:mine"), fetch_redirect_response=False)
        self.assertEqual(Booking.objects.filter(series__isnull=False).count(), 3)
        page = self.client.get(reverse("bookings:mine"))
        self.assertContains(page, "Đã gửi yêu cầu đặt &#x27;Phòng họp A&#x27; 3 buổi hằng tuần, đang chờ duyệt.")

    def test_auto_approved_message_for_series(self):
        self.post(resource=self.free.pk, weeks="2")
        page = self.client.get(reverse("bookings:mine"))
        self.assertContains(page, "2 buổi hằng tuần và đã được duyệt.")

    def test_my_bookings_labels_each_occurrence(self):
        self.post(weeks="3")
        page = self.client.get(reverse("bookings:mine"))
        for label in ("Lặp hàng tuần, buổi 1/3", "Lặp hàng tuần, buổi 2/3", "Lặp hàng tuần, buổi 3/3"):
            self.assertContains(page, label)

    def test_single_bookings_have_no_series_label(self):
        for extra in ({}, {"weeks": "1"}, {"weeks": ""}):
            AuditLog.objects.all().delete()
            Booking.objects.all().delete()
            self.post(**extra)
            booking = Booking.objects.get()
            self.assertIsNone(booking.series_id, extra)
            self.assertNotContains(self.client.get(reverse("bookings:mine")), "Lặp hàng tuần, buổi", msg_prefix=str(extra))

    def test_conflict_shows_every_bad_occurrence_keeps_input_and_creates_nothing(self):
        create_booking(self.users["other"], self.room, at(9, day=21), at(10, day=21), now=NOW)
        create_booking(self.users["other"], self.room, at(9, 30, day=28), at(10, 30, day=28), now=NOW)
        response = self.post(weeks="3")
        self.assertEqual(response.status_code, 200)
        for text in ("2 buổi không hợp lệ", "Thứ Hai 09:00–10:00 ngày 21/12/2026", "Thứ Hai 09:00–10:00 ngày 28/12/2026",
                     "Chưa có buổi nào được tạo"):
            self.assertContains(response, text)
        self.assertContains(response, 'value="Họp"')
        self.assertContains(response, 'value="3"')
        self.assertEqual(Booking.objects.filter(user=self.users["owner"]).count(), 0)

    def test_invalid_weeks_values_show_form_errors_and_create_nothing(self):
        for bad in ("0", "6", "-2", "abc", "2.5"):
            response = self.post(weeks=bad)
            self.assertEqual(response.status_code, 200, bad)
            self.assertTrue(response.context["form"].errors.get("weeks"), bad)
        self.assertEqual(Booking.objects.count(), 0)

    def test_quota_message_is_shown_as_a_normal_form_error(self):
        for i in range(4):
            create_booking(self.users["owner"], self.free, at(8 + i, day=15), at(9 + i, day=15), now=NOW)
        response = self.post(weeks="3")
        self.assertContains(response, "sẽ vượt giới hạn 5")
        self.assertEqual(Booking.objects.filter(series__isnull=False).count(), 0)

    def test_anonymous_user_cannot_create_a_series(self):
        self.client.logout()
        response = self.post(weeks="3")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Booking.objects.count(), 0)

    def test_my_bookings_query_count_does_not_grow_with_series_size(self):
        from django.db import connection as conn
        from django.test.utils import CaptureQueriesContext

        self.post(weeks="2")
        with CaptureQueriesContext(conn) as small:
            self.client.get(reverse("bookings:mine"))
        self.post(date="2026-12-15", start_time="11:00", end_time="12:00", weeks="3")  # thêm 3 buổi nữa
        with CaptureQueriesContext(conn) as large:
            self.client.get(reverse("bookings:mine"))
        self.assertEqual(Booking.objects.count(), 5)
        self.assertEqual(len(large), len(small))

    def test_approver_queue_query_count_does_not_grow_with_series_size(self):
        from django.db import connection as conn
        from django.test.utils import CaptureQueriesContext

        self.post(weeks="2")
        self.client.force_login(self.users["approver"])
        with CaptureQueriesContext(conn) as small:
            self.client.get(reverse("bookings:pending"))
        self.client.force_login(self.users["owner"])
        self.post(date="2026-12-15", start_time="11:00", end_time="12:00", weeks="3")
        self.client.force_login(self.users["approver"])
        with CaptureQueriesContext(conn) as large:
            self.client.get(reverse("bookings:pending"))
        self.assertEqual(len(large), len(small))

    def test_approver_queue_labels_occurrences(self):
        self.post(weeks="2")
        self.client.force_login(self.users["approver"])
        page = self.client.get(reverse("bookings:pending"))
        self.assertContains(page, "Lặp hàng tuần, buổi 1/2")
        self.assertContains(page, "Lặp hàng tuần, buổi 2/2")
