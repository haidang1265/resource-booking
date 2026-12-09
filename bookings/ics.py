"""Dựng file lịch iCalendar (RFC 5545) cho US-11. Hàm thuần, không đụng cơ sở dữ liệu ngoài việc đọc các lượt đặt được truyền vào.

Giờ ghi theo UTC (hậu tố Z), đúng như lưu trong cơ sở dữ liệu; ứng dụng lịch tự đổi sang múi giờ của máy,
nên người dùng ở Việt Nam thấy đúng giờ địa phương. Việt Nam không có giờ mùa hè nên không cần khối VTIMEZONE.
"""

import datetime as dt

from django.conf import settings

from .models import Booking

CRLF = "\r\n"
MAX_OCTETS = 75  # độ dài tối đa của một dòng, không tính CRLF (RFC 5545 mục 3.1)
UID_DOMAIN = "resource-booking"

# Lượt chờ duyệt chưa chắc diễn ra nên đánh dấu "dự kiến"; lượt đã duyệt là "xác nhận".
ICS_STATUS = {Booking.Status.PENDING: "TENTATIVE", Booking.Status.APPROVED: "CONFIRMED"}


def escape_text(value: str) -> str:
    """Escape giá trị kiểu TEXT. Xuống dòng trong dữ liệu người dùng không được tạo ra dòng thuộc tính mới."""
    value = value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n")
    return "".join(ch for ch in value if ch == "\t" or ch >= " " and ch != "\x7f")


def fold(line: str) -> str:
    """Gập dòng dài theo octet UTF-8 (không cắt giữa một ký tự); dòng nối tiếp bắt đầu bằng một dấu cách."""
    if len(line.encode("utf-8")) <= MAX_OCTETS:
        return line
    parts, current, size, limit = [], [], 0, MAX_OCTETS
    for ch in line:
        width = len(ch.encode("utf-8"))
        if size + width > limit:
            parts.append("".join(current))
            current, size, limit = [], 1, MAX_OCTETS  # dấu cách đầu dòng nối tiếp chiếm 1 octet
        current.append(ch)
        size += width
    parts.append("".join(current))
    return (CRLF + " ").join(parts)


def _utc(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _event_lines(booking: Booking, stamp: str) -> list[str]:
    resource = booking.resource
    summary = resource.name + (f" – {booking.purpose}" if booking.purpose else "")
    location = f"{resource.name}, {resource.location}" if resource.location else resource.name
    description = [f"Mục đích: {booking.purpose or '–'}", f"Trạng thái: {booking.get_status_display()}"]
    if booking.status == Booking.Status.PENDING:
        description.append("Lượt đặt chưa được duyệt, có thể bị từ chối.")
    description.append(f"Quản lý lượt đặt: {settings.SITE_URL.rstrip('/')}/bookings/mine/")
    return [
        "BEGIN:VEVENT",
        f"UID:booking-{booking.pk}@{UID_DOMAIN}",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{_utc(booking.start_at)}",
        f"DTEND:{_utc(booking.end_at)}",
        f"SUMMARY:{escape_text(summary)}",
        f"LOCATION:{escape_text(location)}",
        f"DESCRIPTION:{escape_text(chr(10).join(description))}",
        f"STATUS:{ICS_STATUS[booking.status]}",
        "TRANSP:OPAQUE",
        "END:VEVENT",
    ]


def build_ics(bookings, now: dt.datetime) -> str:
    """Nội dung file .ics cho các lượt đặt đang chiếm chỗ (chờ duyệt, đã duyệt); bỏ qua trạng thái khác."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Đặt lịch tài nguyên//VI",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Đặt lịch tài nguyên",
        "X-WR-TIMEZONE:Asia/Ho_Chi_Minh",
    ]
    stamp = _utc(now)
    for booking in bookings:
        if booking.status in ICS_STATUS:
            lines += _event_lines(booking, stamp)
    lines.append("END:VCALENDAR")
    return CRLF.join(fold(line) for line in lines) + CRLF
