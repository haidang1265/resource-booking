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
