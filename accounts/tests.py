from io import StringIO

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.http import HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .models import User
from .permissions import admin_required, approver_required


def make_user(username, role, password="mat-khau-thu-nghiem-1"):
    return User.objects.create_user(username=username, password=password, role=role)


class LoginTests(TestCase):
    """US-01: đăng nhập đúng được vào, sai bị từ chối, chưa đăng nhập không xem được trang chủ."""

    def setUp(self):
        self.user = make_user("nv1", User.Role.STAFF)

    def test_login_page_is_reachable(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)

    def test_correct_credentials_log_in_and_redirect_home(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "nv1", "password": "mat-khau-thu-nghiem-1"}
        )
        self.assertRedirects(response, reverse("accounts:home"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_wrong_password_is_rejected_with_message(self):
        response = self.client.post(reverse("accounts:login"), {"username": "nv1", "password": "sai"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(response, "không đúng")

    def test_home_requires_login(self):
        response = self.client.get(reverse("accounts:home"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('accounts:home')}")

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_with_post_ends_session(self):
        self.client.force_login(self.user)
        self.client.post(reverse("accounts:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)


class RolePermissionTests(TestCase):
    """Phân quyền kiểm ở máy chủ: gọi thẳng view cũng bị chặn (NFR-02)."""

    def setUp(self):
        self.factory = RequestFactory()
        self.staff = make_user("nv", User.Role.STAFF)
        self.approver = make_user("duyet", User.Role.APPROVER)
        self.admin = make_user("qt", User.Role.ADMIN)

        @approver_required
        def approver_view(request):
            return HttpResponse("ok")

        @admin_required
        def admin_view(request):
            return HttpResponse("ok")

        self.approver_view = approver_view
        self.admin_view = admin_view

    def call(self, view, user):
        request = self.factory.get("/thu/")
        request.user = user
        return view(request)

    def test_staff_is_forbidden_from_approver_view(self):
        with self.assertRaises(PermissionDenied):
            self.call(self.approver_view, self.staff)

    def test_approver_and_admin_can_use_approver_view(self):
        self.assertEqual(self.call(self.approver_view, self.approver).status_code, 200)
        self.assertEqual(self.call(self.approver_view, self.admin).status_code, 200)

    def test_only_admin_can_use_admin_view(self):
        with self.assertRaises(PermissionDenied):
            self.call(self.admin_view, self.staff)
        with self.assertRaises(PermissionDenied):
            self.call(self.admin_view, self.approver)
        self.assertEqual(self.call(self.admin_view, self.admin).status_code, 200)

    def test_anonymous_is_redirected_to_login(self):
        from django.contrib.auth.models import AnonymousUser

        response = self.call(self.approver_view, AnonymousUser())
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_role_flags(self):
        self.assertFalse(self.staff.is_approver)
        self.assertTrue(self.approver.is_approver)
        self.assertTrue(self.admin.is_approver)
        self.assertTrue(self.admin.is_system_admin)
        self.assertFalse(self.approver.is_system_admin)


class SeedUsersTests(TestCase):
    def run_seed(self, **options):
        call_command("seed_users", stdout=StringIO(), **options)

    def test_creates_one_user_per_role_with_given_password(self):
        self.run_seed(password="mat-khau-thu-nghiem-2")
        self.assertEqual(User.objects.get(username="admin").role, User.Role.ADMIN)
        self.assertEqual(User.objects.get(username="duyet1").role, User.Role.APPROVER)
        self.assertEqual(User.objects.filter(role=User.Role.STAFF).count(), 2)
        self.assertTrue(User.objects.get(username="nhanvien1").check_password("mat-khau-thu-nghiem-2"))

    def test_only_admin_gets_staff_flags(self):
        self.run_seed(password="mat-khau-thu-nghiem-2")
        self.assertTrue(User.objects.get(username="admin").is_superuser)
        self.assertFalse(User.objects.get(username="duyet1").is_staff)

    def test_is_idempotent(self):
        self.run_seed(password="mat-khau-thu-nghiem-2")
        self.run_seed(password="mat-khau-thu-nghiem-2")
        self.assertEqual(User.objects.count(), 4)

    @override_settings(DEBUG=False)
    def test_requires_password_when_debug_is_off(self):
        with self.assertRaises(CommandError):
            self.run_seed()


class HomePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv", password="x-thu-nghiem-1", first_name="Nhân viên", last_name="Một")
        cls.approver = User.objects.create_user("duyet", password="x-thu-nghiem-1", role=User.Role.APPROVER)

    def test_empty_state_points_to_resources(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:home"))
        self.assertContains(response, "Xin chào, Nhân viên Một")
        self.assertContains(response, "Bạn chưa có lượt đặt nào sắp tới")
        self.assertIsNone(response.context["next_booking"])

    def test_shows_next_upcoming_booking_only_of_this_user(self):
        from datetime import timedelta

        from django.utils import timezone

        from bookings.models import Booking
        from resources.models import Resource

        room = Resource.objects.create(name="Phòng họp A")
        now = timezone.now()
        Booking.objects.create(resource=room, user=self.approver, start_at=now + timedelta(hours=1), end_at=now + timedelta(hours=2), status="APPROVED")
        later = Booking.objects.create(resource=room, user=self.user, start_at=now + timedelta(days=2), end_at=now + timedelta(days=2, hours=1), status="PENDING")
        sooner = Booking.objects.create(resource=room, user=self.user, start_at=now + timedelta(days=1), end_at=now + timedelta(days=1, hours=1), status="APPROVED")
        Booking.objects.create(resource=room, user=self.user, start_at=now + timedelta(hours=3), end_at=now + timedelta(hours=4), status="CANCELLED")
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:home"))
        self.assertEqual(response.context["next_booking"], sooner)
        self.assertNotEqual(response.context["next_booking"], later)

    def test_pending_count_only_for_approvers(self):
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(reverse("accounts:home")), reverse("bookings:pending"))
        self.client.force_login(self.approver)
        response = self.client.get(reverse("accounts:home"))
        self.assertContains(response, reverse("bookings:pending"))
        self.assertEqual(response.context["pending_count"], 0)
