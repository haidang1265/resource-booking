"""Test lưới lịch tuần (bookings/calendar.py): hàm thuần, không cần giao diện."""

from datetime import date

from django.test import TestCase

from accounts.models import User
from resources.models import Resource

from .calendar import build_week, monday_of
from .models import Booking
from .test_services import NOW, add_weekday_hours, at


class CalendarGridTests(TestCase):
    """Tuần của thứ Hai 14/12/2026; thời điểm hiện tại giả định là thứ Hai 07/12/2026 09:00."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        cls.other = User.objects.create_user("nv2", password="x-thu-nghiem-1")
        cls.room = Resource.objects.create(name="Phòng họp A")
        add_weekday_hours(cls.room)  # thứ Hai đến thứ Sáu, 08:00–18:00

    def grid(self, day=date(2026, 12, 14), viewer=None, resource=None):
        return build_week(resource or self.room, day, NOW, viewer or self.user)

    def cell(self, grid, time_label, weekday):
        row = next(r for r in grid.rows if r.label == time_label)
        return row.cells[weekday]

    def test_monday_of_any_day_in_the_week(self):
        for day in (14, 15, 18, 20):  # thứ Hai đến Chủ Nhật 20/12
            self.assertEqual(monday_of(date(2026, 12, day)), date(2026, 12, 14))

    def test_week_has_seven_days_starting_monday(self):
        grid = self.grid(day=date(2026, 12, 17))  # một ngày giữa tuần
        self.assertEqual(grid.days[0], date(2026, 12, 14))
        self.assertEqual(grid.days[-1], date(2026, 12, 20))

    def test_rows_cover_opening_hours_in_half_hour_steps(self):
        grid = self.grid()
        self.assertEqual(grid.rows[0].label, "08:00")
        self.assertEqual(grid.rows[-1].label, "17:30")
        self.assertEqual(len(grid.rows), 20)

    def test_resource_without_opening_hours_has_no_rows(self):
        empty = Resource.objects.create(name="Chưa khai báo giờ")
        self.assertEqual(self.grid(resource=empty).rows, [])

    def test_weekend_is_closed(self):
        grid = self.grid()
        for weekday in (5, 6):
            self.assertEqual(self.cell(grid, "10:00", weekday).state, "closed")

    def test_free_future_slot_carries_its_start_time(self):
        cell = self.cell(self.grid(), "09:00", 0)
        self.assertEqual(cell.state, "free")
        self.assertEqual(cell.start, at(9, 0, day=14))

    def test_slots_before_now_are_past(self):
        grid = self.grid(day=date(2026, 12, 7))  # tuần hiện tại, hiện là 09:00 thứ Hai
        self.assertEqual(self.cell(grid, "08:00", 0).state, "past")
        self.assertEqual(self.cell(grid, "08:30", 0).state, "past")
        self.assertEqual(self.cell(grid, "09:00", 0).state, "free")  # ô đang diễn ra vẫn đặt được

    def test_other_users_booking_blocks_its_slots_and_labels_the_first(self):
        Booking.objects.create(
            resource=self.room, user=self.other, start_at=at(9), end_at=at(10), status=Booking.Status.PENDING
        )
        grid = self.grid()
        first, second = self.cell(grid, "09:00", 0), self.cell(grid, "09:30", 0)
        self.assertEqual((first.state, second.state), ("booked", "booked"))
        self.assertTrue(first.show_label)
        self.assertFalse(second.show_label)
        self.assertEqual(self.cell(grid, "10:00", 0).state, "free")
        self.assertEqual(self.cell(grid, "08:30", 0).state, "free")

    def test_own_booking_is_marked_mine(self):
        Booking.objects.create(
            resource=self.room, user=self.user, start_at=at(14), end_at=at(15), status=Booking.Status.APPROVED
        )
        self.assertEqual(self.cell(self.grid(), "14:00", 0).state, "mine")
        self.assertEqual(self.cell(self.grid(viewer=self.other), "14:00", 0).state, "booked")

    def test_cancelled_and_rejected_bookings_do_not_block(self):
        for status in (Booking.Status.CANCELLED, Booking.Status.REJECTED):
            Booking.objects.create(
                resource=self.room, user=self.other, start_at=at(11), end_at=at(12), status=status
            )
        self.assertEqual(self.cell(self.grid(), "11:00", 0).state, "free")

    def test_booking_on_another_resource_does_not_appear(self):
        other_room = Resource.objects.create(name="Phòng họp B")
        add_weekday_hours(other_room)
        Booking.objects.create(
            resource=other_room, user=self.other, start_at=at(9), end_at=at(10), status=Booking.Status.APPROVED
        )
        self.assertEqual(self.cell(self.grid(), "09:00", 0).state, "free")

    def test_booking_in_another_week_does_not_appear(self):
        Booking.objects.create(
            resource=self.room, user=self.other, start_at=at(9, day=21), end_at=at(10, day=21), status="APPROVED"
        )
        self.assertEqual(self.cell(self.grid(), "09:00", 0).state, "free")

    def test_one_booking_is_one_merged_block(self):
        Booking.objects.create(
            resource=self.room, user=self.other, start_at=at(9), end_at=at(10, 30), status=Booking.Status.APPROVED
        )
        grid = self.grid()
        first = self.cell(grid, "09:00", 0)
        self.assertEqual((first.rowspan, first.covered), (3, False))
        self.assertEqual([self.cell(grid, t, 0).covered for t in ("09:30", "10:00")], [True, True])
        self.assertEqual(self.cell(grid, "10:30", 0).state, "free")
        self.assertEqual(self.cell(grid, "09:00", 1).rowspan, 1)  # ngày khác không bị ảnh hưởng

    def test_back_to_back_bookings_stay_separate_blocks(self):
        for start, end in ((at(9), at(10)), (at(10), at(11))):
            Booking.objects.create(
                resource=self.room, user=self.other, start_at=start, end_at=end, status=Booking.Status.APPROVED
            )
        grid = self.grid()
        self.assertEqual((self.cell(grid, "09:00", 0).rowspan, self.cell(grid, "10:00", 0).rowspan), (2, 2))
        self.assertFalse(self.cell(grid, "10:00", 0).covered)

    def test_every_cell_knows_its_day(self):
        grid = self.grid()
        for row in grid.rows:
            self.assertEqual([cell.day for cell in row.cells], grid.days)

    def test_different_hours_per_weekday_close_the_slots_outside_each_day(self):
        room = Resource.objects.create(name="Giờ khác nhau")
        from datetime import time
        from resources.models import OpeningHours

        OpeningHours.objects.create(resource=room, weekday=0, open_time=time(8), close_time=time(12))
        OpeningHours.objects.create(resource=room, weekday=1, open_time=time(13), close_time=time(17))
        grid = self.grid(resource=room)
        self.assertEqual(self.cell(grid, "08:00", 0).state, "free")
        self.assertEqual(self.cell(grid, "08:00", 1).state, "closed")  # thứ Ba chưa mở lúc 08:00
        self.assertEqual(self.cell(grid, "13:00", 0).state, "closed")  # thứ Hai đã đóng lúc 13:00
        self.assertEqual(self.cell(grid, "13:00", 1).state, "free")
