"""Test trang Hồ sơ: người dùng tự thêm, sửa, xóa email nhận thông báo (FR-08, US-09)."""

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import User


class ProfilePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv1", password="x-thu-nghiem-1", first_name="Nhân viên Một", role=User.Role.STAFF)
        cls.other = User.objects.create_user("nv2", password="x-thu-nghiem-1", email="nv2@demo.local")
        cls.url = reverse("accounts:profile")

    def login(self, user=None):
        self.client.force_login(user or self.user)

    def test_anonymous_goes_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_every_role_can_open_it(self):
        for role in User.Role.values:
            user = User.objects.create_user(f"u-{role}", password="x-thu-nghiem-1", role=role)
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 200, role)

    def test_page_shows_account_facts_but_no_editable_identity_fields(self):
        self.login()
        response = self.client.get(self.url)
        for text in ("nv1", "Nhân viên Một", "Nhân viên"):
            self.assertContains(response, text)
        self.assertEqual(list(response.context["form"].fields), ["email"])

    def test_add_email_saves_normalised_and_confirms(self):
        self.login()
        response = self.client.post(self.url, {"email": "  Nguoi.Dung@Example.COM "}, follow=True)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "nguoi.dung@example.com")
        self.assertContains(response, "gửi tới nguoi.dung@example.com")

    def test_clearing_email_stops_mail_and_says_so(self):
        self.login(self.other)
        response = self.client.post(self.url, {"email": ""}, follow=True)
        self.other.refresh_from_db()
        self.assertEqual(self.other.email, "")
        self.assertContains(response, "sẽ không nhận thư")

    def test_invalid_email_is_rejected_and_nothing_changes(self):
        self.login(self.other)
        for bad in ("khong-phai-email", "a@", "a b@c.com", "x" * 250 + "@a.com"):
            response = self.client.post(self.url, {"email": bad})
            self.assertEqual(response.status_code, 200, bad)
            self.assertTrue(response.context["form"].errors, bad)
            self.other.refresh_from_db()
            self.assertEqual(self.other.email, "nv2@demo.local", bad)

    def test_same_address_may_be_used_by_two_accounts(self):
        self.login()
        self.client.post(self.url, {"email": "nv2@demo.local"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "nv2@demo.local")

    def test_only_own_profile_changes_and_other_fields_are_ignored(self):
        self.login()
        self.client.post(self.url, {"email": "toi@example.com", "role": "ADMIN", "username": "hacker", "first_name": "X", "is_superuser": "on"})
        self.user.refresh_from_db()
        self.other.refresh_from_db()
        self.assertEqual((self.user.email, self.user.role, self.user.username, self.user.first_name, self.user.is_superuser),
                         ("toi@example.com", User.Role.STAFF, "nv1", "Nhân viên Một", False))
        self.assertEqual(self.other.email, "nv2@demo.local")

    def test_get_does_not_change_anything(self):
        self.login(self.other)
        response = self.client.get(self.url, {"email": "doi@example.com"})
        self.assertFalse(response.context["form"].is_bound)
        self.assertNotContains(response, "doi@example.com")
        self.other.refresh_from_db()
        self.assertEqual(self.other.email, "nv2@demo.local")

    def test_no_mail_is_sent_by_saving_the_profile(self):
        self.login()
        self.client.post(self.url, {"email": "toi@example.com"})
        self.assertEqual(mail.outbox, [])


class ProfileLinksTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.no_email = User.objects.create_user("a", password="x-thu-nghiem-1")
        cls.with_email = User.objects.create_user("b", password="x-thu-nghiem-1", email="b@example.com")

    def test_topbar_links_to_profile(self):
        # Dùng người đã có email: người chưa có email còn thấy nút "Thêm email" cùng địa chỉ, che mất lỗi.
        self.client.force_login(self.with_email)
        response = self.client.get(reverse("accounts:home"))
        self.assertNotContains(response, "Thêm email")
        self.assertContains(response, f'href="{reverse("accounts:profile")}"')

    def test_home_nudges_users_without_email_only(self):
        self.client.force_login(self.no_email)
        self.assertContains(self.client.get(reverse("accounts:home")), "Bạn chưa thêm email")
        self.client.force_login(self.with_email)
        self.assertNotContains(self.client.get(reverse("accounts:home")), "Bạn chưa thêm email")

    def test_profile_page_has_no_nudge_banner(self):
        self.client.force_login(self.no_email)
        self.assertNotContains(self.client.get(reverse("accounts:profile")), "Bạn chưa thêm email")

    def test_added_email_is_what_the_decision_mail_uses(self):
        """Liên thông: email tự thêm ở Hồ sơ là địa chỉ nhận thư khi lượt đặt được duyệt."""
        from bookings.models import Booking
        from bookings.notifications import build_decision_email
        from resources.models import Resource
        from datetime import timedelta
        from django.utils import timezone

        room = Resource.objects.create(name="Phòng họp A")
        start = timezone.now() + timedelta(days=1)
        booking = Booking.objects.create(resource=room, user=self.no_email, start_at=start, end_at=start + timedelta(hours=1), status=Booking.Status.APPROVED, decided_by=self.with_email)
        self.assertIsNone(build_decision_email(booking))
        self.client.force_login(self.no_email)
        self.client.post(reverse("accounts:profile"), {"email": "toi@example.com"})
        booking = Booking.objects.select_related("resource", "user", "decided_by").get(pk=booking.pk)
        self.assertEqual(build_decision_email(booking).to, ["toi@example.com"])
