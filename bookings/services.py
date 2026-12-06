"""Quy tắc nghiệp vụ đặt lịch (ADR-09). View chỉ gọi vào đây, không tự kiểm tra quy tắc.

Mỗi quy tắc gắn với mã trong docs/PROJECT.md (BR-xx). Khi vi phạm, hàm ném
BookingRuleError với `code` để kiểm thử và `message` tiếng Việt cho người dùng.
"""

from datetime import datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User
from resources.models import Resource

from .models import Booking

# Mã lỗi
NOT_AWARE = "NOT_AWARE"
END_BEFORE_START = "END_BEFORE_START"
RESOURCE_INACTIVE = "RESOURCE_INACTIVE"
NOT_ALIGNED = "NOT_ALIGNED"
TOO_SHORT = "TOO_SHORT"
TOO_LONG = "TOO_LONG"
IN_PAST = "IN_PAST"
TOO_FAR = "TOO_FAR"
OUTSIDE_HOURS = "OUTSIDE_HOURS"
OVERLAP = "OVERLAP"
QUOTA = "QUOTA"


class BookingRuleError(Exception):
    """Lượt đặt vi phạm một quy tắc nghiệp vụ."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _fmt(moment: datetime) -> str:
    """Định dạng theo giờ Việt Nam để hiển thị cho người dùng (BR-13)."""
    return timezone.localtime(moment).strftime("%H:%M ngày %d/%m/%Y")


def _fmt_range(start: datetime, end: datetime) -> str:
    local_start, local_end = timezone.localtime(start), timezone.localtime(end)
    if local_start.date() == local_end.date():
        return f"{local_start:%H:%M}–{local_end:%H:%M} ngày {local_start:%d/%m/%Y}"
    return f"{_fmt(start)} đến {_fmt(end)}"


def _check_time_shape(resource: Resource, start: datetime, end: datetime, now: datetime) -> None:
    """Các quy tắc chỉ phụ thuộc vào bản thân khung giờ (BR-04 đến BR-06)."""
    if timezone.is_naive(start) or timezone.is_naive(end):
        raise BookingRuleError(NOT_AWARE, "Thời gian đặt phải có múi giờ.")
    if end <= start:
        raise BookingRuleError(END_BEFORE_START, "Giờ kết thúc phải sau giờ bắt đầu.")
    if not resource.is_active:
        raise BookingRuleError(RESOURCE_INACTIVE, f"'{resource.name}' đang tạm ngưng nhận đặt.")

    step = settings.BOOKING_STEP_MINUTES
    local_start, local_end = timezone.localtime(start), timezone.localtime(end)
    for local in (local_start, local_end):
        if local.second or local.microsecond or local.minute % step:
            raise BookingRuleError(
                NOT_ALIGNED, f"Giờ đặt phải tròn theo bước {step} phút (ví dụ 09:00, 09:{step:02d})."
            )

    minutes = (end - start) / timedelta(minutes=1)
    if minutes < settings.BOOKING_MIN_MINUTES:
        raise BookingRuleError(TOO_SHORT, f"Mỗi lượt đặt tối thiểu {settings.BOOKING_MIN_MINUTES} phút.")
    if minutes > settings.BOOKING_MAX_MINUTES:
        hours = settings.BOOKING_MAX_MINUTES / 60
        raise BookingRuleError(TOO_LONG, f"Mỗi lượt đặt tối đa {hours:g} giờ. Hãy chia thành nhiều lượt.")

    if start < now:
        raise BookingRuleError(IN_PAST, "Không thể đặt vào thời điểm đã qua.")
    latest = now + timedelta(days=settings.BOOKING_MAX_ADVANCE_DAYS)
    if start > latest:
        raise BookingRuleError(
            TOO_FAR, f"Chỉ được đặt trước tối đa {settings.BOOKING_MAX_ADVANCE_DAYS} ngày. Hãy chọn ngày sớm hơn."
        )

    # BR-04: trong giờ mở cửa của đúng ngày, và không vắt qua nửa đêm.
    hours = resource.opening_hours.filter(weekday=local_start.weekday()).first()
    inside = (
        hours is not None
        and local_start.date() == local_end.date()
        and hours.open_time <= local_start.time()
        and local_end.time() <= hours.close_time
    )
    if not inside:
        if hours is None:
            detail = "Tài nguyên không mở cửa vào ngày này."
        else:
            detail = f"Giờ mở cửa ngày này là {hours.open_time:%H:%M}–{hours.close_time:%H:%M}."
        raise BookingRuleError(OUTSIDE_HOURS, f"Khung giờ nằm ngoài giờ mở cửa. {detail}")


def _find_conflict(resource: Resource, start: datetime, end: datetime):
    """Lượt đang chiếm chỗ giao với [start, end) (BR-02, BR-03). Dùng để báo lỗi dễ hiểu."""
    return (
        Booking.objects.filter(
            resource=resource,
            status__in=Booking.ACTIVE_STATUSES,
            start_at__lt=end,
            end_at__gt=start,
        )
        .order_by("start_at")
        .first()
    )


def _overlap_error(conflict: Booking | None) -> BookingRuleError:
    if conflict is None:
        return BookingRuleError(OVERLAP, "Khung giờ này vừa được người khác đặt. Hãy chọn khung giờ khác.")
    return BookingRuleError(
        OVERLAP,
        f"Khung giờ bị trùng với một lượt đặt khác ({_fmt_range(conflict.start_at, conflict.end_at)}). "
        "Hãy chọn khung giờ khác.",
    )


def create_booking(
    user: User,
    resource: Resource,
    start: datetime,
    end: datetime,
    purpose: str = "",
    now: datetime | None = None,
) -> Booking:
    """Tạo lượt đặt nếu thỏa mọi quy tắc, ngược lại ném BookingRuleError.

    Trùng lịch được bảo đảm bởi ràng buộc ở cơ sở dữ liệu (ADR-03). Kiểm tra
    trước chỉ để báo lỗi dễ hiểu; nếu hai yêu cầu đua nhau, lỗi IntegrityError
    được dịch thành cùng loại lỗi OVERLAP.
    """
    now = now or timezone.now()
    _check_time_shape(resource, start, end, now)

    try:
        with transaction.atomic():
            # Khóa dòng người dùng để hai lượt đặt đồng thời của cùng một người
            # không cùng vượt hạn mức (BR-07).
            User.objects.select_for_update().get(pk=user.pk)

            conflict = _find_conflict(resource, start, end)
            if conflict is not None:
                raise _overlap_error(conflict)

            active = Booking.objects.filter(
                user=user, status__in=Booking.ACTIVE_STATUSES, end_at__gt=now
            ).count()
            if active >= settings.BOOKING_MAX_ACTIVE_PER_USER:
                raise BookingRuleError(
                    QUOTA,
                    f"Bạn đang có {active} lượt đặt chưa diễn ra, đã đạt giới hạn "
                    f"{settings.BOOKING_MAX_ACTIVE_PER_USER}. Hãy hủy hoặc chờ một lượt kết thúc.",
                )

            status = Booking.Status.PENDING if resource.requires_approval else Booking.Status.APPROVED  # BR-11
            return Booking.objects.create(
                resource=resource, user=user, start_at=start, end_at=end, purpose=purpose, status=status
            )
    except IntegrityError:
        # Có người ghi chen vào giữa lúc kiểm tra và lúc ghi.
        raise _overlap_error(_find_conflict(resource, start, end)) from None
