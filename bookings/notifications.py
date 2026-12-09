"""Email thông báo kết quả duyệt (FR-08, US-09).

Gửi sau khi giao dịch đã commit (xem `bookings/services.py`) để không bao giờ báo cho người đặt một kết quả
mà cuối cùng bị hoàn tác. Gửi lỗi (SMTP chết, địa chỉ sai) chỉ được ghi log, không làm hỏng thao tác duyệt:
người duyệt đã quyết định xong, và kết quả vẫn xem được ở trang "Lượt đặt của tôi".
"""

import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from .models import Booking

logger = logging.getLogger(__name__)


def _when(booking: Booking) -> str:
    start, end = timezone.localtime(booking.start_at), timezone.localtime(booking.end_at)
    if start.date() == end.date():
        return f"{start:%H:%M}–{end:%H:%M} ngày {start:%d/%m/%Y}"
    return f"{start:%H:%M %d/%m/%Y} đến {end:%H:%M %d/%m/%Y}"


def _name(user) -> str:
    return user.get_full_name() or user.get_username()


def build_decision_email(booking: Booking) -> EmailMessage | None:
    """Soạn email cho người đặt, hoặc None nếu không cần gửi (chưa có địa chỉ, hoặc không phải duyệt/từ chối)."""
    owner = booking.user
    if not owner.email:
        return None
    approved = booking.status == Booking.Status.APPROVED
    if not approved and booking.status != Booking.Status.REJECTED:
        return None

    outcome = "đã được duyệt" if approved else "bị từ chối"
    lines = [
        f"Chào {_name(owner)},",
        "",
        f"Lượt đặt {booking.resource.name} của bạn {outcome}.",
        "",
        f"Tài nguyên: {booking.resource.name}",
        f"Thời gian: {_when(booking)}",
    ]
    if booking.purpose:
        lines.append(f"Mục đích: {booking.purpose}")
    if booking.decided_by_id:
        lines.append(f"Người xử lý: {_name(booking.decided_by)}")
    if not approved and booking.decision_reason:
        lines += ["", f"Lý do: {booking.decision_reason}"]
    lines += ["", f"Xem các lượt đặt của bạn: {settings.SITE_URL.rstrip('/')}/bookings/mine/"]

    return EmailMessage(
        subject=f"[Đặt lịch] Lượt đặt {booking.resource.name} {outcome}",
        body="\n".join(lines) + "\n",
        to=[owner.email],
    )


def send_decision_email(booking_id: int) -> bool:
    """Gửi email kết quả. Trả về True nếu đã gửi; không bao giờ ném lỗi ra ngoài."""
    try:
        booking = Booking.objects.select_related("resource", "user", "decided_by").get(pk=booking_id)
        message = build_decision_email(booking)
        if message is None:
            return False
        message.send(fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 - xem docstring của module: gửi lỗi không được làm hỏng thao tác duyệt
        logger.exception(
            "Không gửi được email kết quả cho lượt đặt #%s (qua %s:%s)", booking_id, settings.EMAIL_HOST, settings.EMAIL_PORT
        )
        return False
