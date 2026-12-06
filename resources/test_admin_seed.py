from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from bookings.models import Booking

from .models import OpeningHours, Resource


class SeedResourcesTests(TestCase):
    def run_seed(self):
        call_command("seed_resources", stdout=StringIO())

    def test_creates_resources_with_weekday_opening_hours(self):
        self.run_seed()
        self.assertEqual(Resource.objects.count(), 5)
        self.assertEqual(OpeningHours.objects.count(), 25)
        room = Resource.objects.get(name="Phòng họp A")
        self.assertEqual(sorted(room.opening_hours.values_list("weekday", flat=True)), [0, 1, 2, 3, 4])

    def test_equipment_does_not_need_approval(self):
        self.run_seed()
        self.assertFalse(Resource.objects.get(name="Máy chiếu di động").requires_approval)
        self.assertTrue(Resource.objects.get(name="Phòng họp A").requires_approval)

    def test_is_idempotent(self):
        self.run_seed()
        self.run_seed()
        self.assertEqual(Resource.objects.count(), 5)
        self.assertEqual(OpeningHours.objects.count(), 25)

    def test_assigns_sample_approver_only_to_resources_that_need_approval(self):
        call_command("seed_users", password="mat-khau-thu-nghiem-3", stdout=StringIO())
        self.run_seed()
        approver = User.objects.get(username="duyet1")
        self.assertIn(Resource.objects.get(name="Phòng họp A"), approver.approver_of.all())
        self.assertNotIn(Resource.objects.get(name="Máy chiếu di động"), approver.approver_of.all())


class AdminSiteTests(TestCase):
    """US-02: quản trị quản lý tài nguyên; lượt đặt chỉ xem để không vượt quy tắc nghiệp vụ."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            "qt", password="x-thu-nghiem-1", role=User.Role.ADMIN, email="qt@demo.local"
        )
        cls.staff = User.objects.create_user("nv", password="x-thu-nghiem-1")

    def test_admin_can_open_resource_pages(self):
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse("admin:resources_resource_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:resources_resource_add")).status_code, 200)

    def test_booking_admin_is_read_only(self):
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse("admin:bookings_booking_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:bookings_booking_add")).status_code, 403)

    def test_regular_staff_cannot_use_admin_site(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("admin:resources_resource_changelist"))
        self.assertEqual(response.status_code, 302)  # chuyển tới trang đăng nhập quản trị
        self.assertIn("/admin/login/", response["Location"])
