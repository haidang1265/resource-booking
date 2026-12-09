"""Test xuất lịch .ics (US-11, FR-09)."""

import datetime as dt
from unittest import mock

from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from resources.models import Resource

from . import ics
from .ics import build_ics, escape_text, fold
from .models import Booking
from .services import approve_booking, cancel_booking, create_booking, create_series, reject_booking
from .test_decisions import make_users
from .test_services import NOW, add_weekday_hours, at

S = Booking.Status
CRLF = "\r\n"  # viết thẳng, không lấy từ bookings.ics, để đổi hằng trong mã thì test vẫn bắt được


def unfold(text):
    """Đảo của fold theo RFC 5545: bỏ CRLF kèm một dấu cách đầu dòng."""
    return text.replace(CRLF + " ", "")


def parse(text):
    """Tách file thành danh sách sự kiện, mỗi sự kiện là dict thuộc tính -> giá trị (đã unfold, chưa unescape)."""
    events, current = [], None
    for line in unfold(text).split(CRLF):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            events.append(current)
            current = None
        elif current is not None and line:
            name, _, value = line.partition(":")
            current[name] = value
    return events


class EscapeTests(SimpleTestCase):
    def test_special_characters_are_escaped(self):
        self.assertEqual(escape_text(r"a,b;c\d"), r"a\,b\;c\\d")

    def test_all_newline_styles_become_literal_backslash_n(self):
        for raw in ("a\nb", "a\r\nb", "a\rb"):
            self.assertEqual(escape_text(raw), "a\\nb", repr(raw))

    def test_control_characters_are_dropped_but_tab_and_vietnamese_stay(self):
        self.assertEqual(escape_text("a\x00b\x07c\x7fd\te"), "abcd\te")
        self.assertEqual(escape_text("Phòng họp Ánh Dương"), "Phòng họp Ánh Dương")

    def test_backslash_is_escaped_before_other_characters(self):
        self.assertEqual(escape_text(r"\;"), r"\\\;")  # \ ; thành \\ \;


class FoldTests(SimpleTestCase):
    def physical_lines(self, folded):
        return folded.split(CRLF)

    def test_short_line_is_unchanged_and_exactly_75_octets_is_not_folded(self):
        self.assertEqual(fold("SUMMARY:abc"), "SUMMARY:abc")
        line = "X" * 75
        self.assertEqual(fold(line), line)

    def test_76_octets_is_folded_and_every_physical_line_fits(self):
        folded = fold("X" * 76)
        lines = self.physical_lines(folded)
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(len(line.encode()) <= 75 for line in lines))
        self.assertTrue(lines[1].startswith(" "))
        self.assertEqual(unfold(folded), "X" * 76)

    def test_multibyte_characters_are_never_split_and_content_survives(self):
        original = "SUMMARY:" + "Phòng họp lớn tầng ba – Nguyễn Thị Ánh Dương, ưu tiên " * 5
        folded = fold(original)
        for line in self.physical_lines(folded):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
            line.encode("utf-8").decode("utf-8")  # không ném lỗi: không cắt giữa ký tự
        self.assertEqual(unfold(folded), original)

    def test_line_short_in_characters_but_long_in_octets_is_still_folded(self):
        original = "S:" + "ế" * 40  # 42 ký tự nhưng 2 + 120 = 122 octet
        self.assertLessEqual(len(original), 75)
        folded = fold(original)
        self.assertIn(CRLF + " ", folded)
        self.assertTrue(all(len(line.encode()) <= 75 for line in self.physical_lines(folded)))
        self.assertEqual(unfold(folded), original)

    def test_three_byte_characters_at_the_boundary(self):
        original = "D:" + "€" * 100  # mỗi ký tự 3 octet
        folded = fold(original)
        self.assertTrue(all(len(line.encode()) <= 75 for line in self.physical_lines(folded)))
        self.assertEqual(unfold(folded), original)


class IcsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = make_users()
        cls.room = Resource.objects.create(name="Phòng họp A", location="Tầng 3", requires_approval=True)
        cls.room.approvers.add(cls.users["approver"])
        add_weekday_hours(cls.room)
        cls.free = Resource.objects.create(name="Máy chiếu", requires_approval=False)
        add_weekday_hours(cls.free)

    def book(self, hour=9, day=14, purpose="Họp nhóm", resource=None, user="owner", length=1):
        return create_booking(self.users[user], resource or self.room, at(hour, day=day), at(hour + length, day=day), purpose, now=NOW)


class BuildIcsTests(IcsTestCase):
    def build(self, *bookings):
        return build_ics(list(bookings), NOW)

    def test_calendar_envelope_and_crlf_line_endings(self):
        text = self.build(self.book())
        self.assertTrue(text.startswith("BEGIN:VCALENDAR" + CRLF + "VERSION:2.0" + CRLF))
        self.assertTrue(text.endswith("END:VCALENDAR" + CRLF))
        self.assertNotIn("\n", text.replace(CRLF, ""))  # không còn LF lẻ
        self.assertNotIn("\r", text.replace(CRLF, ""))
        for needle in ("PRODID:", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-TIMEZONE:Asia/Ho_Chi_Minh"):
            self.assertIn(needle, text)

    def test_empty_list_is_still_a_valid_calendar(self):
        text = build_ics([], NOW)
        self.assertEqual(parse(text), [])
        self.assertIn("BEGIN:VCALENDAR", text)
        self.assertIn("END:VCALENDAR", text)

    def test_times_are_utc_instants_of_the_vietnam_local_time(self):
        event = parse(self.build(self.book(hour=9)))[0]
        self.assertEqual(event["DTSTART"], "20261214T020000Z")  # 09:00 giờ Việt Nam = 02:00 UTC
        self.assertEqual(event["DTEND"], "20261214T030000Z")
        self.assertEqual(event["DTSTAMP"], "20261207T020000Z")  # NOW = 09:00 giờ Việt Nam

    def test_late_evening_local_time_crosses_to_the_previous_utc_day(self):
        booking = Booking.objects.create(
            resource=self.room, user=self.users["owner"], start_at=at(0, 30), end_at=at(1, 30), status=S.APPROVED
        )
        event = parse(self.build(booking))[0]
        self.assertEqual(event["DTSTART"], "20261213T173000Z")

    def test_event_fields_for_an_approved_booking(self):
        booking = self.book(resource=self.free, purpose="Họp, nhóm; A")
        event = parse(self.build(booking))[0]
        self.assertEqual(event["UID"], f"booking-{booking.pk}@resource-booking")
        self.assertEqual(event["SUMMARY"], r"Máy chiếu – Họp\, nhóm\; A")
        self.assertEqual(event["LOCATION"], "Máy chiếu")  # tài nguyên không có vị trí
        self.assertEqual(event["STATUS"], "CONFIRMED")
        self.assertEqual(event["TRANSP"], "OPAQUE")
        self.assertIn("Trạng thái: Đã duyệt", event["DESCRIPTION"])
        self.assertNotIn("chưa được duyệt", event["DESCRIPTION"])

    def test_pending_is_tentative_and_says_it_may_be_refused(self):
        event = parse(self.build(self.book()))[0]
        self.assertEqual(event["STATUS"], "TENTATIVE")
        self.assertEqual(event["LOCATION"], "Phòng họp A\\, Tầng 3")
        self.assertIn("chưa được duyệt", event["DESCRIPTION"])

    def test_summary_without_purpose_is_just_the_resource_name(self):
        event = parse(self.build(self.book(purpose="")))[0]
        self.assertEqual(event["SUMMARY"], "Phòng họp A")
        self.assertIn("Mục đích: –", event["DESCRIPTION"])

    @override_settings(SITE_URL="https://dat-lich.example.vn/")
    def test_description_links_to_my_bookings_without_double_slash(self):
        event = parse(self.build(self.book()))[0]
        self.assertIn("https://dat-lich.example.vn/bookings/mine/", event["DESCRIPTION"])
        self.assertNotIn("vn//bookings", event["DESCRIPTION"])

    def test_rejected_and_cancelled_bookings_are_skipped_even_if_passed_in(self):
        rejected = self.book(hour=9)
        reject_booking(self.users["approver"], rejected.pk, "Không phù hợp", now=NOW)
        cancelled = self.book(hour=11)
        cancel_booking(self.users["owner"], cancelled.pk, now=NOW)
        kept = self.book(hour=13)
        events = parse(self.build(*Booking.objects.order_by("pk")))
        self.assertEqual([e["UID"] for e in events], [f"booking-{kept.pk}@resource-booking"])

    def test_uids_are_unique_stable_and_independent_of_export_time(self):
        a, b = self.book(hour=9), self.book(hour=11)
        first = [e["UID"] for e in parse(self.build(a, b))]
        later = [e["UID"] for e in parse(build_ics([a, b], NOW + dt.timedelta(days=1)))]
        self.assertEqual(first, later)
        self.assertEqual(len(set(first)), 2)

    def test_series_occurrences_are_separate_events_one_week_apart(self):
        bookings = create_series(self.users["owner"], self.free, at(9), at(10), "Giao ban", 3, now=NOW)
        events = parse(self.build(*bookings))
        self.assertEqual([e["DTSTART"] for e in events], ["20261214T020000Z", "20261221T020000Z", "20261228T020000Z"])
        self.assertEqual(len({e["UID"] for e in events}), 3)

    def test_user_text_cannot_inject_extra_properties_or_events(self):
        evil = "x\r\nATTENDEE:mailto:evil@example.com\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nSUMMARY:giả"
        booking = self.book(purpose=evil[:200])
        text = self.build(booking)
        events = parse(text)
        self.assertEqual(len(events), 1)
        self.assertNotIn("ATTENDEE", events[0])
        self.assertFalse(any(line.startswith("ATTENDEE") for line in unfold(text).split(CRLF)))
        starts = [line for line in unfold(text).split(CRLF) if line.startswith(("BEGIN:", "END:"))]
        self.assertEqual(starts, ["BEGIN:VCALENDAR", "BEGIN:VEVENT", "END:VEVENT", "END:VCALENDAR"])
        self.assertIn("\\nATTENDEE:mailto:evil@example.com", events[0]["SUMMARY"])  # chỉ còn là chữ trong giá trị

    def test_long_vietnamese_text_is_folded_and_unfolds_back(self):
        purpose = "Họp giao ban kế hoạch quý – ưu tiên các hạng mục thi công tầng ba, ba ba ba"[:200]
        text = self.build(self.book(purpose=purpose))
        for line in text.split(CRLF):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        self.assertIn(f"Phòng họp A – {purpose}".replace(",", "\\,"), unfold(text))

    def test_output_is_accepted_by_an_independent_parser_when_available(self):
        try:
            from icalendar import Calendar
        except ImportError:
            self.skipTest("chưa cài icalendar (chỉ dùng để kiểm chéo, không bắt buộc)")
        bookings = [self.book(hour=9, purpose="Họp, nhóm; \\ A"), self.book(hour=11, resource=self.free)]
        calendar = Calendar.from_ical(self.build(*bookings))
        events = list(calendar.walk("VEVENT"))
        self.assertEqual(len(events), 2)
        self.assertEqual(str(events[0]["SUMMARY"]), "Phòng họp A – Họp, nhóm; \\ A")
        self.assertEqual(events[0].DTSTART, dt.datetime(2026, 12, 14, 2, 0, tzinfo=dt.timezone.utc))
        self.assertEqual(events[1].DTEND, dt.datetime(2026, 12, 14, 5, 0, tzinfo=dt.timezone.utc))  # 11:00–12:00 VN = 04:00–05:00 UTC


class IcsViewTests(IcsTestCase):
    def setUp(self):
        patcher = mock.patch("django.utils.timezone.now", return_value=NOW)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.url = reverse("bookings:calendar_ics")
        self.client.force_login(self.users["owner"])

    def uids(self):
        return {e["UID"] for e in parse(self.client.get(self.url).content.decode())}

    def test_url_is_under_bookings_mine(self):
        self.assertEqual(self.url, "/bookings/mine/calendar.ics")

    def test_download_headers(self):
        self.book()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/calendar; charset=utf-8")
        self.assertEqual(response["Content-Disposition"], 'attachment; filename="lich-dat-tai-nguyen.ics"')
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("private", response["Cache-Control"])

    def test_body_is_utf8_with_vietnamese_intact(self):
        self.book(purpose="Họp ban Ánh Dương")
        body = self.client.get(self.url).content
        self.assertIn("Họp ban Ánh Dương".encode("utf-8"), unfold(body.decode("utf-8")).encode("utf-8"))

    def test_anonymous_is_redirected_to_login_and_gets_no_calendar(self):
        self.book()
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])
        self.assertNotIn(b"VEVENT", response.content)

    def test_only_get_is_allowed(self):
        for method in ("post", "put", "delete"):
            self.assertEqual(getattr(self.client, method)(self.url).status_code, 405, method)

    def test_contains_only_my_own_bookings(self):
        mine = self.book(hour=9)
        theirs = self.book(hour=11, user="other")
        self.assertEqual(self.uids(), {f"booking-{mine.pk}@resource-booking"})
        self.client.force_login(self.users["other"])
        self.assertEqual(self.uids(), {f"booking-{theirs.pk}@resource-booking"})

    def test_approver_and_admin_also_get_only_their_own_bookings(self):
        self.book(hour=9)  # của owner
        for name in ("approver", "admin"):
            self.client.force_login(self.users[name])
            self.assertEqual(self.uids(), set(), name)

    def test_includes_pending_and_approved_excludes_rejected_cancelled_and_past(self):
        pending = self.book(hour=9)
        approved = self.book(hour=11)
        approve_booking(self.users["approver"], approved.pk, now=NOW)
        rejected = self.book(hour=13)
        reject_booking(self.users["approver"], rejected.pk, "Không phù hợp", now=NOW)
        cancelled = self.book(hour=15)
        cancel_booking(self.users["owner"], cancelled.pk, now=NOW)
        past = Booking.objects.create(
            resource=self.room, user=self.users["owner"], start_at=at(8, day=4), end_at=at(9, day=4), status=S.APPROVED
        )
        self.assertEqual(self.uids(), {f"booking-{pending.pk}@resource-booking", f"booking-{approved.pk}@resource-booking"})
        self.assertNotIn(f"booking-{past.pk}@resource-booking", self.uids())

    def test_booking_in_progress_is_included_until_it_ends(self):
        running = Booking.objects.create(
            resource=self.room, user=self.users["owner"], start_at=at(8, day=7), end_at=at(10, day=7), status=S.APPROVED
        )  # NOW là 09:00 ngày 07/12
        self.assertIn(f"booking-{running.pk}@resource-booking", self.uids())

    def test_booking_ending_exactly_now_is_excluded(self):
        ended = Booking.objects.create(
            resource=self.room, user=self.users["owner"], start_at=at(8, day=7), end_at=at(9, day=7), status=S.APPROVED
        )
        self.assertNotIn(f"booking-{ended.pk}@resource-booking", self.uids())

    def test_events_are_sorted_by_start_time(self):
        late = self.book(hour=15)
        early = self.book(hour=9)
        events = parse(self.client.get(self.url).content.decode())
        self.assertEqual([e["UID"] for e in events], [f"booking-{early.pk}@resource-booking", f"booking-{late.pk}@resource-booking"])

    def test_nobody_booked_gives_an_empty_but_valid_calendar(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(parse(response.content.decode()), [])

    def test_query_count_does_not_grow_with_the_number_of_bookings(self):
        self.book(hour=9)
        with CaptureQueriesContext(connection) as small:
            self.client.get(self.url)
        for hour in (10, 11, 12, 13):
            self.book(hour=hour, resource=self.free)
        with CaptureQueriesContext(connection) as large:
            self.client.get(self.url)
        self.assertEqual(len(large), len(small))

    def test_my_bookings_page_offers_the_download_only_when_there_is_something_to_export(self):
        page = reverse("bookings:mine")
        self.assertNotContains(self.client.get(page), self.url)
        self.book()
        self.assertContains(self.client.get(page), f'href="{self.url}"')
        self.assertContains(self.client.get(page), "Tải lịch (.ics)")
