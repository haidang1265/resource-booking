"""Test giao diện: danh sách tài nguyên, lịch tuần, form đặt chỗ, lượt đặt của tôi."""

from unittest import mock

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from resources.models import Resource

from .models import Booking
from .services import create_booking
from .test_services import NOW, add_weekday_hours, at


class ViewTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("nv", password="x-thu-nghiem-1")
        cls.other = User.objects.create_user("nv2", password="x-thu-nghiem-1")
        cls.room = Resource.objects.create(name="Phòng họp A", requires_approval=True)
        add_weekday_hours(cls.room)

    def setUp(self):
        patcher = mock.patch("django.utils.timezone.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client.force_login(self.user)

    def calendar_url(self, resource=None):
        return reverse("resources:calendar", args=[(resource or self.room).pk])

    def post_booking(self, start="09:00", end="10:00", day="2026-12-14", resource=None, purpose="Họp nhóm", **extra):
        data = {
            "resource": (resource or self.room).pk,
            "date": day,
            "start_time": start,
            "end_time": end,
            "purpose": purpose,
            **extra,  # trường thừa, dùng để thử gửi lén user_id
        }
        return self.client.post(reverse("bookings:new"), data)


class AccessTests(ViewTestCase):
    def test_pages_require_login(self):
        self.client.logout()
        for url in (
            reverse("resources:list"),
            self.calendar_url(),
            reverse("bookings:new") + f"?resource={self.room.pk}",
            reverse("bookings:mine"),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn(reverse("accounts:login"), response["Location"])

    def test_post_to_booking_form_requires_login(self):
        self.client.logout()
        response = self.post_booking()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Booking.objects.count(), 0)


class ResourceListTests(ViewTestCase):
    def test_lists_active_resources_only(self):
        Resource.objects.create(name="Phòng đã đóng", is_active=False)
        response = self.client.get(reverse("resources:list"))
        self.assertContains(response, "Phòng họp A")
        self.assertNotContains(response, "Phòng đã đóng")

    def test_links_to_calendar(self):
        response = self.client.get(reverse("resources:list"))
        self.assertContains(response, self.calendar_url())


class CalendarViewTests(ViewTestCase):
    def test_renders_week_with_free_slot_links(self):  # US-03
        response = self.client.get(self.calendar_url() + "?week=2026-12-14")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Phòng họp A")
        self.assertContains(response, f"?resource={self.room.pk}&date=2026-12-14&start=08:00")
        self.assertContains(response, "14/12/2026 – 20/12/2026")

    def test_invalid_week_falls_back_to_current_week(self):
        response = self.client.get(self.calendar_url() + "?week=khong-hop-le")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "07/12/2026 – 13/12/2026")

    def test_legend_names_every_cell_state(self):
        response = self.client.get(self.calendar_url())
        for label in ("Trống", "Của bạn", "Đã duyệt", "Chờ duyệt", "Không mở cửa", "Đã qua"):
            self.assertContains(response, label)

    def test_default_is_current_week_without_link_back_to_it(self):
        response = self.client.get(self.calendar_url())
        self.assertContains(response, "07/12/2026 – 13/12/2026")
        self.assertNotContains(response, "Tuần này")

    def test_other_week_offers_link_back_to_current_week(self):
        response = self.client.get(self.calendar_url() + "?week=2026-12-21")
        self.assertContains(response, "Tuần này")

    def test_shows_booked_slots_without_naming_other_users(self):
        create_booking(self.other, self.room, at(9), at(10), now=NOW)
        response = self.client.get(self.calendar_url() + "?week=2026-12-14")
        # Chú thích lịch đã có chữ "Chờ duyệt", nên kiểm khối của lượt đặt: có khoảng giờ và lớp trạng thái.
        self.assertContains(response, "09:00–10:00")
        self.assertContains(response, "slot--booked slot--pending")
        self.assertNotContains(response, "nv2")
        self.assertNotContains(response, "Của bạn ·")  # chú thích màu có chữ "Của bạn", nhãn trong ô thì có dấu ·

    def test_marks_own_booking(self):
        create_booking(self.user, self.room, at(9), at(10), now=NOW)
        response = self.client.get(self.calendar_url() + "?week=2026-12-14")
        self.assertContains(response, "Của bạn · Chờ duyệt")
        self.assertContains(response, "slot--mine slot--pending")

    def test_unknown_or_inactive_resource_is_404(self):
        self.assertEqual(self.client.get(reverse("resources:calendar", args=[99999])).status_code, 404)
        closed = Resource.objects.create(name="Phòng đã đóng", is_active=False)
        self.assertEqual(self.client.get(self.calendar_url(closed)).status_code, 404)

    def test_resource_without_hours_explains_why_it_cannot_be_booked(self):
        empty = Resource.objects.create(name="Chưa khai báo giờ")
        response = self.client.get(self.calendar_url(empty))
        self.assertContains(response, "chưa được khai báo giờ mở cửa")


class BookingFormTests(ViewTestCase):
    def test_form_is_prefilled_from_clicked_slot(self):
        response = self.client.get(
            reverse("bookings:new") + f"?resource={self.room.pk}&date=2026-12-14&start=09:00"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="2026-12-14"')
        self.assertContains(response, 'value="09:00"')
        self.assertContains(response, 'value="10:00"')  # mặc định dài 1 giờ

    def test_form_tolerates_garbage_query_values(self):
        response = self.client.get(reverse("bookings:new") + f"?resource={self.room.pk}&date=xx&start=yy")
        self.assertEqual(response.status_code, 200)

    def test_missing_resource_redirects_to_resource_list(self):
        response = self.client.get(reverse("bookings:new"))
        self.assertRedirects(response, reverse("resources:list"))

    def test_non_numeric_resource_redirects_to_resource_list(self):
        response = self.client.get(reverse("bookings:new") + "?resource=abc")
        self.assertRedirects(response, reverse("resources:list"))

    def test_inactive_resource_is_404(self):
        closed = Resource.objects.create(name="Phòng đã đóng", is_active=False)
        self.assertEqual(self.client.get(reverse("bookings:new") + f"?resource={closed.pk}").status_code, 404)

    def test_valid_booking_is_created_and_user_is_redirected(self):  # TC-01 qua giao diện
        response = self.post_booking(purpose="Họp nhóm")
        self.assertRedirects(response, reverse("bookings:mine"))
        booking = Booking.objects.get()
        self.assertEqual((booking.user, booking.resource), (self.user, self.room))
        self.assertEqual(booking.start_at, at(9))
        self.assertEqual(booking.end_at, at(10))
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertEqual(booking.purpose, "Họp nhóm")

    def test_success_message_says_waiting_for_approval(self):
        response = self.post_booking()
        followed = self.client.get(response["Location"])
        self.assertContains(followed, "đang chờ duyệt")

    def test_auto_approved_resource_says_approved(self):
        projector = Resource.objects.create(name="Máy chiếu", requires_approval=False)
        add_weekday_hours(projector)
        response = self.post_booking(resource=projector)
        followed = self.client.get(response["Location"])
        self.assertContains(followed, "đã được duyệt")
        self.assertEqual(Booking.objects.get().status, Booking.Status.APPROVED)

    def test_overlap_shows_conflicting_slot_and_saves_nothing(self):  # TC-02 qua giao diện
        create_booking(self.other, self.room, at(9), at(10), now=NOW)
        response = self.post_booking(start="09:30", end="10:30")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "09:00–10:00 ngày 14/12/2026")
        self.assertEqual(Booking.objects.count(), 1)

    def test_outside_opening_hours_is_explained(self):  # TC-05 qua giao diện
        response = self.post_booking(start="07:00", end="08:00")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ngoài giờ mở cửa")
        self.assertContains(response, "08:00–18:00")
        self.assertEqual(Booking.objects.count(), 0)

    def test_end_before_start_is_explained(self):
        response = self.post_booking(start="10:00", end="09:00")
        self.assertContains(response, "Giờ kết thúc phải sau giờ bắt đầu")
        self.assertEqual(Booking.objects.count(), 0)

    def test_too_long_is_explained(self):  # TC-07 qua giao diện
        response = self.post_booking(start="08:00", end="14:00")
        self.assertContains(response, "tối đa 4 giờ")

    def test_invalid_date_shows_field_error(self):
        response = self.post_booking(day="khong-phai-ngay")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Booking.objects.count(), 0)
        self.assertTrue(response.context["form"].errors["date"])

    def test_failed_post_keeps_what_user_typed(self):
        response = self.post_booking(start="07:00", end="08:00", purpose="Giữ lại nội dung này")
        self.assertContains(response, "Giữ lại nội dung này")

    def test_user_is_taken_from_session_not_from_form(self):
        """Không thể đặt hộ người khác bằng cách thêm trường vào form."""
        self.post_booking(user=self.other.pk, user_id=self.other.pk)
        self.assertEqual(Booking.objects.get().user, self.user)


class MyBookingsTests(ViewTestCase):
    def test_shows_only_own_bookings(self):
        create_booking(self.user, self.room, at(9), at(10), purpose="Của tôi", now=NOW)
        create_booking(self.other, self.room, at(11), at(12), purpose="Của người khác", now=NOW)
        response = self.client.get(reverse("bookings:mine"))
        self.assertContains(response, "Của tôi")
        self.assertNotContains(response, "Của người khác")

    def test_upcoming_and_history_are_separated(self):
        upcoming = create_booking(self.user, self.room, at(9), at(10), purpose="Sắp tới", now=NOW)
        cancelled = create_booking(self.user, self.room, at(11), at(12), purpose="Đã hủy rồi", now=NOW)
        cancelled.status = Booking.Status.CANCELLED
        cancelled.save()
        response = self.client.get(reverse("bookings:mine"))
        self.assertEqual([b.pk for b in response.context["upcoming"]], [upcoming.pk])
        self.assertEqual([b.pk for b in response.context["history"]], [cancelled.pk])

    def test_finished_booking_goes_to_history(self):
        past = Booking.objects.create(
            resource=self.room, user=self.user, start_at=at(9, day=1), end_at=at(10, day=1), status="APPROVED"
        )
        response = self.client.get(reverse("bookings:mine"))
        self.assertEqual(list(response.context["upcoming"]), [])
        self.assertEqual([b.pk for b in response.context["history"]], [past.pk])

    def test_empty_state_has_link_to_resources(self):
        response = self.client.get(reverse("bookings:mine"))
        self.assertContains(response, "chưa có lượt đặt nào sắp diễn ra")


class ResourceListPageTests(ViewTestCase):
    def test_groups_follow_room_equipment_vehicle_order_and_skip_empty_groups(self):
        Resource.objects.create(name="Xe 7 chỗ", type=Resource.Type.VEHICLE)
        Resource.objects.create(name="Máy chiếu", type=Resource.Type.EQUIPMENT)
        groups = self.client.get(reverse("resources:list")).context["groups"]
        self.assertEqual([g["label"] for g in groups], ["Phòng", "Thiết bị", "Xe"])
        only_rooms = Resource.objects.exclude(type=Resource.Type.ROOM)
        only_rooms.delete()
        groups = self.client.get(reverse("resources:list")).context["groups"]
        self.assertEqual([g["label"] for g in groups], ["Phòng"])

    def test_card_shows_hours_and_approval_mode(self):
        response = self.client.get(reverse("resources:list"))
        self.assertContains(response, "Thứ Hai – Thứ Sáu: 08:00–18:00")
        self.assertContains(response, "Cần duyệt")

    def test_empty_list_offers_admin_a_way_to_add(self):
        Resource.objects.all().delete()
        self.assertContains(self.client.get(reverse("resources:list")), "Chưa có tài nguyên nào để đặt")
        self.assertNotContains(self.client.get(reverse("resources:list")), "Thêm tài nguyên")
        self.client.force_login(User.objects.create_user("qt", password="x-thu-nghiem-1", role=User.Role.ADMIN))
        self.assertContains(self.client.get(reverse("resources:list")), "Thêm tài nguyên")


class BookingFormSideInfoTests(ViewTestCase):
    def test_form_lists_hours_and_limits_from_settings(self):
        response = self.client.get(reverse("bookings:new") + f"?resource={self.room.pk}")
        self.assertContains(response, "Thứ Hai – Thứ Sáu: 08:00–18:00")
        self.assertContains(response, "từ 30 phút đến 4 giờ")
        self.assertContains(response, "theo bước 15 phút")
        self.assertContains(response, "tối đa 30 ngày")
        self.assertContains(response, "tối đa 5 lượt")

    def test_form_limits_follow_settings(self):
        with self.settings(BOOKING_MAX_MINUTES=90, BOOKING_MAX_ADVANCE_DAYS=7):
            response = self.client.get(reverse("bookings:new") + f"?resource={self.room.pk}")
        self.assertContains(response, "từ 30 phút đến 1 giờ 30 phút")
        self.assertContains(response, "tối đa 7 ngày")


class PageChromeTests(ViewTestCase):
    def test_current_page_is_marked_in_navigation(self):
        for name, link_name in (("resources:list", "resources:list"), ("bookings:mine", "bookings:mine")):
            html = self.client.get(reverse(name)).content.decode()
            marked = f'href="{reverse(link_name)}" aria-current="page"'
            self.assertIn(marked, html, name)
        calendar = self.client.get(self.calendar_url()).content.decode()
        self.assertIn(f'href="{reverse("resources:list")}" aria-current="page"', calendar)

    def test_stylesheet_is_linked_and_served(self):
        from django.contrib.staticfiles import finders

        self.assertContains(self.client.get(reverse("resources:list")), "css/app.css")
        self.assertIsNotNone(finders.find("css/app.css"))
        self.assertIsNotNone(finders.find("fonts/be-vietnam-pro-vietnamese-600-normal.woff2"))

    def test_flash_messages_carry_their_level(self):
        response = self.post_booking(start="07:00", end="08:00")  # lỗi hiện trong form, không phải flash
        self.assertEqual(response.status_code, 200)
        ok = self.post_booking()
        page = self.client.get(ok["Location"]).content.decode()
        self.assertIn('class="flash flash--success"', page)
