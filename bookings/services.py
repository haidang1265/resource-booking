"""Quy tắc nghiệp vụ đặt lịch (ADR-09). View chỉ gọi vào đây, không tự kiểm tra quy tắc.

Mỗi quy tắc gắn với mã trong docs/PROJECT.md (BR-xx). Khi vi phạm, hàm ném
BookingRuleError với `code` để kiểm thử và `message` tiếng Việt cho người dùng.
"""

from datetime import datetime, timedelta
from functools import partial

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from accounts.models import User
from resources.models import Resource

from . import notifications
from .models import AuditLog, Booking, BookingSeries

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
BAD_SERIES = "BAD_SERIES"
SERIES_REJECTED = "SERIES_REJECTED"
DEADLOCK_SQLSTATE = "40P01"  # mã lỗi deadlock của PostgreSQL
DEADLOCK_ATTEMPTS = 3
INVALID_TRANSITION = "INVALID_TRANSITION"
REASON_REQUIRED = "REASON_REQUIRED"
TOO_LATE = "TOO_LATE"
SELF_APPROVAL = "SELF_APPROVAL"


class BookingRuleError(Exception):
    """Lượt đặt vi phạm một quy tắc nghiệp vụ."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class SeriesRuleError(BookingRuleError):
    """Chuỗi đặt lặp bị từ chối cả chuỗi (BR-12). `failures` liệt kê từng buổi không hợp lệ và lý do."""

    def __init__(self, code: str, message: str, failures=()):
        super().__init__(code, message)
        self.failures = list(failures)  # [(bắt đầu, kết thúc, lý do)]

    @property
    def lines(self) -> list[str]:
        """Mỗi buổi lỗi một dòng, để hiển thị cho người dùng."""
        return [f"{_describe(start, end)}: {reason}" for start, end, reason in self.failures]


WEEKDAY_NAMES = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


def _describe(start: datetime, end: datetime) -> str:
    return f"{WEEKDAY_NAMES[timezone.localtime(start).weekday()]} {_fmt_range(start, end)}"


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

    for attempt in range(1, DEADLOCK_ATTEMPTS + 1):
        try:
            return _insert_booking(user, resource, start, end, purpose, now)
        except OperationalError as error:
            # Hai người khác nhau đặt chồng giờ đúng cùng lúc có thể khiến PostgreSQL phát hiện deadlock khi
            # kiểm ràng buộc loại trừ và hủy một giao dịch. Dữ liệu vẫn đúng, nhưng người bị hủy không nên thấy
            # lỗi 500: thử lại, lần sau sẽ thấy lượt của người thắng và báo trùng lịch như bình thường.
            if not _is_deadlock(error) or attempt == DEADLOCK_ATTEMPTS:
                raise


def _is_deadlock(error: OperationalError) -> bool:
    return getattr(error.__cause__, "sqlstate", None) == DEADLOCK_SQLSTATE


def _lock_for_booking(user: User, resource: Resource) -> None:
    """Khóa trước khi kiểm tra và ghi, trong giao dịch đang mở.

    Khóa dòng người dùng để hai lượt đặt đồng thời của cùng một người không cùng vượt hạn mức (BR-07).
    Khóa dòng tài nguyên để các lượt đặt cùng tài nguyên xếp hàng với nhau. Nếu không, nhiều người cùng ghi vào
    ràng buộc loại trừ sẽ chờ lẫn nhau và PostgreSQL hủy bớt bằng deadlock. Thứ tự khóa luôn là người dùng rồi
    tài nguyên nên không tạo vòng chờ. Ràng buộc ở CSDL vẫn là lớp bảo vệ cuối.
    """
    User.objects.select_for_update().get(pk=user.pk)
    Resource.objects.select_for_update(no_key=True).get(pk=resource.pk)


def _insert_booking(user, resource, start, end, purpose, now) -> Booking:
    """Một lần thử tạo lượt đặt trong giao dịch riêng (phải gọi ở ngoài mọi giao dịch khác)."""
    try:
        with transaction.atomic():
            _lock_for_booking(user, resource)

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
            booking = Booking.objects.create(
                resource=resource, user=user, start_at=start, end_at=end, purpose=purpose, status=status
            )
            _log(booking, "", status, user, now)  # BR-14
            return booking
    except IntegrityError:
        # Có người ghi chen vào giữa lúc kiểm tra và lúc ghi.
        raise _overlap_error(_find_conflict(resource, start, end)) from None


# --- Duyệt, từ chối, hủy (BR-08, BR-09, BR-10) -------------------------------------------

_S = Booking.Status

# Bảng chuyển trạng thái hợp lệ (BR-09). Mọi chuyển khác bị cấm.
ALLOWED_TRANSITIONS = {
    (_S.PENDING, _S.APPROVED),
    (_S.PENDING, _S.REJECTED),
    (_S.PENDING, _S.CANCELLED),
    (_S.APPROVED, _S.CANCELLED),
}

_VERB = {_S.APPROVED: "duyệt", _S.REJECTED: "từ chối", _S.CANCELLED: "hủy"}


def can_decide(actor: User, resource: Resource) -> bool:
    """Người được duyệt/từ chối: quản trị, hoặc người duyệt được gán cho tài nguyên này."""
    if actor.is_system_admin:
        return True
    return actor.role == User.Role.APPROVER and resource.approvers.filter(pk=actor.pk).exists()


def can_cancel(actor: User, booking: Booking) -> bool:
    """Chỉ người đặt hoặc quản trị được hủy (BR-08)."""
    return actor.is_system_admin or booking.user_id == actor.pk


def pending_for(actor: User, now: datetime | None = None):
    """Hàng chờ duyệt của một người: các lượt chờ duyệt chưa kết thúc thuộc tài nguyên họ phụ trách."""
    now = now or timezone.now()
    queue = Booking.objects.filter(status=_S.PENDING, end_at__gt=now).select_related("resource", "user", "series")
    if actor.is_system_admin:
        return queue.order_by("start_at")
    if actor.role != User.Role.APPROVER:
        return queue.none()
    return queue.filter(resource__approvers=actor).order_by("start_at")


def _lock(booking_id: int) -> Booking:
    # Khóa dòng để hai người cùng xử lý một lượt đặt phải xếp hàng; người sau thấy trạng thái mới.
    return Booking.objects.select_for_update(of=("self",)).select_related("resource").get(pk=booking_id)


def _weekly_slots(start: datetime, end: datetime, weeks: int) -> list[tuple[datetime, datetime]]:
    """Các khung giờ của chuỗi: cùng giờ, cùng thứ theo giờ Việt Nam, cách nhau đúng 7 ngày (BR-17)."""
    tz = timezone.get_current_timezone()
    local_start, local_end = timezone.localtime(start), timezone.localtime(end)
    slots = []
    for week in range(weeks):
        shift = timedelta(days=7 * week)
        slots.append(
            (
                datetime.combine(local_start.date() + shift, local_start.time(), tzinfo=tz),
                datetime.combine(local_end.date() + shift, local_end.time(), tzinfo=tz),
            )
        )
    return slots


def _series_rejected(count: int, failures) -> SeriesRuleError:
    return SeriesRuleError(
        SERIES_REJECTED,
        f"Không đặt được chuỗi {count} buổi vì {len(failures)} buổi không hợp lệ. Chưa có buổi nào được tạo.",
        failures,
    )


def create_series(
    user: User,
    resource: Resource,
    start: datetime,
    end: datetime,
    purpose: str = "",
    weeks: int = 2,
    now: datetime | None = None,
) -> list[Booking]:
    """Đặt lặp hàng tuần: tạo `weeks` lượt cùng giờ, cùng thứ, cách nhau 7 ngày (US-10).

    Tất cả hoặc không gì cả (BR-12): mỗi buổi được kiểm tra đủ mọi quy tắc như một lượt đặt riêng; nếu có buổi
    nào không hợp lệ hoặc bị trùng thì không buổi nào được tạo, và lỗi liệt kê từng buổi có vấn đề. Mỗi buổi tính
    vào hạn mức của người đặt (BR-07, BR-17).
    """
    now = now or timezone.now()
    if isinstance(weeks, bool) or not isinstance(weeks, int) or not 2 <= weeks <= settings.BOOKING_MAX_SERIES:
        raise BookingRuleError(BAD_SERIES, f"Đặt lặp hàng tuần cần từ 2 đến {settings.BOOKING_MAX_SERIES} buổi.")
    if timezone.is_naive(start) or timezone.is_naive(end):
        raise BookingRuleError(NOT_AWARE, "Thời gian đặt phải có múi giờ.")

    slots = _weekly_slots(start, end, weeks)
    failures = []
    for slot_start, slot_end in slots:
        try:
            _check_time_shape(resource, slot_start, slot_end, now)
        except BookingRuleError as error:
            failures.append((slot_start, slot_end, error.message, error.code))
    if failures and len({message for _, _, message, _ in failures}) == 1 and len(failures) == len(slots):
        # Mọi buổi hỏng giống hệt nhau (ví dụ giờ không tròn bước): đó là lỗi của chính khung giờ, báo như đặt một lượt.
        raise BookingRuleError(failures[0][3], failures[0][2])
    if failures:
        raise _series_rejected(len(slots), [f[:3] for f in failures])

    for attempt in range(1, DEADLOCK_ATTEMPTS + 1):
        try:
            return _insert_series(user, resource, slots, purpose, now)
        except OperationalError as error:
            if not _is_deadlock(error) or attempt == DEADLOCK_ATTEMPTS:
                raise


def _conflict_failures(resource: Resource, slots) -> list:
    failures = []
    for slot_start, slot_end in slots:
        conflict = _find_conflict(resource, slot_start, slot_end)
        if conflict is not None:
            reason = f"trùng với một lượt đặt khác ({_fmt_range(conflict.start_at, conflict.end_at)})"
            failures.append((slot_start, slot_end, reason[0].upper() + reason[1:]))
    return failures


def _insert_series(user, resource, slots, purpose, now) -> list[Booking]:
    """Một lần thử tạo cả chuỗi trong giao dịch riêng (phải gọi ở ngoài mọi giao dịch khác)."""
    try:
        with transaction.atomic():
            _lock_for_booking(user, resource)

            failures = _conflict_failures(resource, slots)
            if failures:
                raise _series_rejected(len(slots), failures)

            active = Booking.objects.filter(
                user=user, status__in=Booking.ACTIVE_STATUSES, end_at__gt=now
            ).count()
            if active + len(slots) > settings.BOOKING_MAX_ACTIVE_PER_USER:
                raise BookingRuleError(
                    QUOTA,
                    f"Bạn đang có {active} lượt chưa diễn ra; thêm {len(slots)} buổi sẽ vượt giới hạn "
                    f"{settings.BOOKING_MAX_ACTIVE_PER_USER}. Hãy hủy bớt hoặc đặt ít buổi hơn.",
                )

            status = Booking.Status.PENDING if resource.requires_approval else Booking.Status.APPROVED  # BR-11
            series = BookingSeries.objects.create(occurrences=len(slots))
            bookings = []
            for index, (slot_start, slot_end) in enumerate(slots, start=1):
                booking = Booking.objects.create(
                    resource=resource,
                    user=user,
                    start_at=slot_start,
                    end_at=slot_end,
                    purpose=purpose,
                    status=status,
                    series=series,
                    series_index=index,
                )
                _log(booking, "", status, user, now)  # BR-14
                bookings.append(booking)
            return bookings
    except IntegrityError:
        # Có người ghi chen vào giữa lúc kiểm tra và lúc ghi: báo lại theo cách của BR-12.
        failures = _conflict_failures(resource, slots)
        if failures:
            raise _series_rejected(len(slots), failures) from None
        raise BookingRuleError(OVERLAP, "Có khung giờ vừa được người khác đặt. Hãy thử lại.") from None


def _log(booking: Booking, old_status: str, new_status: str, actor: User, now: datetime, reason: str = "") -> None:
    """Ghi nhật ký (BR-14). Luôn gọi trong cùng giao dịch với thay đổi trạng thái."""
    AuditLog.objects.create(
        booking=booking, actor=actor, from_status=old_status, to_status=new_status, reason=reason, at=now
    )


def _move(booking: Booking, new_status: str, actor: User, now: datetime, reason: str = "") -> Booking:
    if (booking.status, new_status) not in ALLOWED_TRANSITIONS:
        raise BookingRuleError(
            INVALID_TRANSITION,
            f"Lượt đặt này đang ở trạng thái '{Booking.Status(booking.status).label}' "
            f"nên không thể {_VERB[new_status]}.",
        )
    old_status = booking.status
    booking.status = new_status
    booking.decided_by = actor
    booking.decided_at = now
    booking.decision_reason = reason
    booking.save(update_fields=["status", "decided_by", "decided_at", "decision_reason", "updated_at"])
    _log(booking, old_status, new_status, actor, now, reason)  # BR-14
    return booking


def _notify_after_commit(booking: Booking) -> None:
    """Hẹn gửi email kết quả cho người đặt sau khi giao dịch commit; nếu hoàn tác thì không gửi gì (FR-08)."""
    transaction.on_commit(partial(notifications.send_decision_email, booking.pk))


def approve_booking(actor: User, booking_id: int, now: datetime | None = None) -> Booking:
    """Duyệt một lượt chờ duyệt. Không ai được tự duyệt lượt của chính mình."""
    now = now or timezone.now()
    with transaction.atomic():
        booking = _lock(booking_id)
        if not can_decide(actor, booking.resource):
            raise PermissionDenied
        if booking.user_id == actor.pk:
            raise BookingRuleError(SELF_APPROVAL, "Bạn không thể tự duyệt lượt đặt của chính mình.")
        # Kiểm trạng thái trước để người nhận lỗi biết lượt đã được xử lý rồi.
        if (booking.status, _S.APPROVED) in ALLOWED_TRANSITIONS and booking.start_at <= now:
            raise BookingRuleError(TOO_LATE, "Lượt đặt này đã quá giờ bắt đầu nên không thể duyệt nữa.")
        _move(booking, _S.APPROVED, actor, now)
        _notify_after_commit(booking)
        return booking


def reject_booking(actor: User, booking_id: int, reason: str, now: datetime | None = None) -> Booking:
    """Từ chối một lượt chờ duyệt; bắt buộc có lý do (BR-10)."""
    now = now or timezone.now()
    reason = (reason or "").strip()
    with transaction.atomic():
        booking = _lock(booking_id)
        if not can_decide(actor, booking.resource):
            raise PermissionDenied
        if (booking.status, _S.REJECTED) not in ALLOWED_TRANSITIONS:
            return _move(booking, _S.REJECTED, actor, now)  # ném INVALID_TRANSITION
        if not reason:
            raise BookingRuleError(REASON_REQUIRED, "Hãy nhập lý do từ chối để người đặt biết.")
        _move(booking, _S.REJECTED, actor, now, reason)
        _notify_after_commit(booking)
        return booking


def cancel_booking(actor: User, booking_id: int, reason: str = "", now: datetime | None = None) -> Booking:
    """Hủy lượt đặt trước giờ bắt đầu. Chỉ người đặt hoặc quản trị (BR-08)."""
    now = now or timezone.now()
    with transaction.atomic():
        booking = _lock(booking_id)
        if not can_cancel(actor, booking):
            raise PermissionDenied
        if (booking.status, _S.CANCELLED) in ALLOWED_TRANSITIONS and booking.start_at <= now:
            raise BookingRuleError(TOO_LATE, "Lượt đặt này đã bắt đầu nên không thể hủy nữa.")
        return _move(booking, _S.CANCELLED, actor, now, (reason or "").strip())
