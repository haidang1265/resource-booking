from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from bookings.models import Booking
from bookings.services import pending_for


@login_required
def home(request):
    """Trang chủ: lượt đặt tiếp theo của người dùng và lối tắt theo vai trò."""
    now = timezone.now()
    next_booking = (
        Booking.objects.filter(user=request.user, status__in=Booking.ACTIVE_STATUSES, end_at__gt=now)
        .select_related("resource")
        .order_by("start_at")
        .first()
    )
    pending_count = pending_for(request.user, now).count() if request.user.is_approver else 0
    return render(request, "accounts/home.html", {"next_booking": next_booking, "pending_count": pending_count})
