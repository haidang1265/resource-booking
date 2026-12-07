"""Dựng lưới lịch tuần cho một tài nguyên (US-03, FR-03).

Hàm thuần: nhận dữ liệu, trả về cấu trúc để template vẽ, nên kiểm thử được độc lập với giao diện.
Mỗi ô là một khung 30 phút của một ngày; trạng thái ô:

- closed: ngoài giờ mở cửa hoặc ngày không mở cửa
- past:   đã qua, không đặt được
- free:   còn trống, bấm để đặt
- booked: người khác đã đặt (chờ duyệt hoặc đã duyệt)
- mine:   của chính người đang xem
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from .models import Booking

SLOT_MINUTES = 30


@dataclass
class Cell:
    state: str
    start: datetime | None = None
    booking: Booking | None = None
    show_label: bool = False  # chỉ ghi nhãn ở ô đầu tiên của một lượt đặt
    rowspan: int = 1  # số ô liền nhau của cùng một lượt đặt, để vẽ thành một khối
    covered: bool = False  # ô nằm trong khối của ô phía trên, không vẽ riêng
    day: date | None = None


@dataclass
class Row:
    label: str
    cells: list[Cell]


@dataclass
class WeekGrid:
    days: list[date]
    rows: list[Row]


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _minutes(moment: time) -> int:
    return moment.hour * 60 + moment.minute


def build_week(resource, any_day: date, now: datetime, user) -> WeekGrid:
    """Lưới tuần (thứ Hai đến Chủ Nhật) chứa `any_day`, theo giờ Việt Nam."""
    monday = monday_of(any_day)
    days = [monday + timedelta(days=offset) for offset in range(7)]

    hours = {h.weekday: h for h in resource.opening_hours.all()}
    if not hours:
        return WeekGrid(days=days, rows=[])

    tz = timezone.get_current_timezone()
    first = min(_minutes(h.open_time) for h in hours.values()) // SLOT_MINUTES * SLOT_MINUTES
    latest_close = max(_minutes(h.close_time) for h in hours.values())
    last = -(-latest_close // SLOT_MINUTES) * SLOT_MINUTES  # làm tròn lên

    week_start = datetime.combine(monday, time.min).replace(tzinfo=tz)
    week_end = week_start + timedelta(days=7)
    bookings = list(
        Booking.objects.filter(
            resource=resource,
            status__in=Booking.ACTIVE_STATUSES,
            start_at__lt=week_end,
            end_at__gt=week_start,
        )
        .select_related("user")
        .order_by("start_at")
    )

    slot = timedelta(minutes=SLOT_MINUTES)
    rows = []
    for minute in range(first, last, SLOT_MINUTES):
        slot_time = time(minute // 60, minute % 60)
        cells = []
        for day in days:
            day_hours = hours.get(day.weekday())
            if (
                day_hours is None
                or minute < _minutes(day_hours.open_time)
                or minute + SLOT_MINUTES > _minutes(day_hours.close_time)
            ):
                cells.append(Cell("closed", day=day))
                continue

            slot_start = datetime.combine(day, slot_time).replace(tzinfo=tz)
            slot_end = slot_start + slot
            booking = next((b for b in bookings if b.start_at < slot_end and b.end_at > slot_start), None)
            if booking is not None:
                state = "mine" if booking.user_id == user.id else "booked"
                cells.append(
                    Cell(state, slot_start, booking, show_label=booking.start_at > slot_start - slot, day=day)
                )
            elif slot_end <= now:
                cells.append(Cell("past", slot_start, day=day))
            else:
                cells.append(Cell("free", slot_start, day=day))
        rows.append(Row(label=f"{minute // 60:02d}:{minute % 60:02d}", cells=cells))

    _merge_runs(rows, len(days))
    return WeekGrid(days=days, rows=rows)


def _merge_runs(rows: list[Row], columns: int) -> None:
    """Gộp các ô liền nhau của cùng một lượt đặt: ô đầu giữ rowspan, các ô sau đánh dấu covered."""
    for column in range(columns):
        anchor = None
        for row in rows:
            cell = row.cells[column]
            if cell.booking is not None and anchor is not None and anchor.booking.pk == cell.booking.pk:
                anchor.rowspan += 1
                cell.covered = True
            else:
                anchor = cell if cell.booking is not None else None
