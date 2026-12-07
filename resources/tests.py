from datetime import time

from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import User

from .models import OpeningHours, Resource


class ResourceModelTests(TestCase):
    def test_defaults_require_approval_and_are_active(self):
        room = Resource.objects.create(name="Phòng họp 1")
        self.assertTrue(room.requires_approval)
        self.assertTrue(room.is_active)
        self.assertEqual(str(room), "Phòng họp 1")

    def test_name_is_unique(self):
        Resource.objects.create(name="Phòng họp 1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Resource.objects.create(name="Phòng họp 1")

    def test_can_assign_approvers(self):
        room = Resource.objects.create(name="Phòng họp 1")
        approver = User.objects.create_user("duyet", password="x-thu-nghiem-1", role=User.Role.APPROVER)
        room.approvers.add(approver)
        self.assertIn(room, approver.approver_of.all())


class OpeningHoursTests(TestCase):
    def setUp(self):
        self.room = Resource.objects.create(name="Phòng họp 1")

    def test_valid_hours_are_saved(self):
        hours = OpeningHours.objects.create(
            resource=self.room, weekday=OpeningHours.Weekday.MONDAY, open_time=time(8), close_time=time(18)
        )
        self.assertEqual(str(hours), "Phòng họp 1 · Thứ Hai 08:00–18:00")

    def test_close_must_be_after_open(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            OpeningHours.objects.create(resource=self.room, weekday=1, open_time=time(18), close_time=time(8))

    def test_only_one_interval_per_weekday(self):
        OpeningHours.objects.create(resource=self.room, weekday=2, open_time=time(8), close_time=time(12))
        with self.assertRaises(IntegrityError), transaction.atomic():
            OpeningHours.objects.create(resource=self.room, weekday=2, open_time=time(13), close_time=time(17))


class HoursSummaryTests(TestCase):
    def setUp(self):
        self.room = Resource.objects.create(name="Phòng họp A")

    def add(self, weekday, opens=time(8), closes=time(18)):
        OpeningHours.objects.create(resource=self.room, weekday=weekday, open_time=opens, close_time=closes)

    def test_no_hours_gives_empty_list(self):
        self.assertEqual(self.room.hours_summary(), [])

    def test_consecutive_days_with_same_hours_are_merged(self):
        for weekday in range(5):
            self.add(weekday)
        self.assertEqual(self.room.hours_summary(), ["Thứ Hai – Thứ Sáu: 08:00–18:00"])

    def test_single_day_has_no_range(self):
        self.add(5, time(8), time(12))
        self.assertEqual(self.room.hours_summary(), ["Thứ Bảy: 08:00–12:00"])

    def test_different_hours_or_gaps_make_separate_lines(self):
        self.add(0)
        self.add(1)
        self.add(2, time(13), time(17))
        self.add(4)
        self.assertEqual(
            self.room.hours_summary(),
            ["Thứ Hai – Thứ Ba: 08:00–18:00", "Thứ Tư: 13:00–17:00", "Thứ Sáu: 08:00–18:00"],
        )
