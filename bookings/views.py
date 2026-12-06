"""View đặt lịch. Mỏng: nhận yêu cầu, gọi bookings/services.py, hiển thị kết quả (ADR-09)."""

import datetime as dt

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from resources.models import Resource

from .calendar import build_week, monday_of
from .forms import BookingForm
from .models import Booking
from .services import BookingRuleError, create_booking


def _parse_date(value, default: dt.date) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return default


@login_required
def calendar_view(request, pk):
    """Lịch tuần của một tài nguyên (US-03)."""
    resource = get_object_or_404(Resource, pk=pk, is_active=True)
    now = timezone.now()
    today = timezone.localdate(now)
    monday = monday_of(_parse_date(request.GET.get("week"), today))
    grid = build_week(resource, monday, now, request.user)
    return render(
        request,
        "bookings/calendar.html",
        {
            "resource": resource,
            "grid": grid,
            "monday": monday,
            "sunday": monday + dt.timedelta(days=6),
            "prev_week": monday - dt.timedelta(days=7),
            "next_week": monday + dt.timedelta(days=7),
            "this_week": monday_of(today),
            "is_current_week": monday == monday_of(today),
        },
    )


def _initial_from_query(request) -> dict:
    """Điền sẵn ngày và giờ khi bấm vào một ô trống trên lịch."""
    day = _parse_date(request.GET.get("date"), timezone.localdate())
    try:
        start = dt.time.fromisoformat(request.GET.get("start", "09:00")).replace(second=0, microsecond=0)
    except ValueError:
        start = dt.time(9, 0)
    end_moment = dt.datetime.combine(day, start) + dt.timedelta(hours=1)
    end = end_moment.time() if end_moment.date() == day else dt.time(23, 59)
    return {"date": day, "start_time": start, "end_time": end}


@login_required
def new_booking(request):
    """Form đặt lịch (US-04). Lỗi nghiệp vụ hiện ngay trên form với thông báo nêu rõ lý do."""
    raw_pk = request.POST.get("resource") or request.GET.get("resource") or ""
    if not raw_pk.isdigit():
        return redirect("resources:list")
    resource = get_object_or_404(Resource, pk=int(raw_pk), is_active=True)

    if request.method == "POST":
        form = BookingForm(request.POST)
        if form.is_valid():
            start, end = form.to_datetimes()
            try:
                booking = create_booking(
                    request.user, resource, start, end, form.cleaned_data["purpose"], now=timezone.now()
                )
            except BookingRuleError as error:
                form.add_error(None, error.message)
            else:
                if booking.status == Booking.Status.APPROVED:
                    messages.success(request, f"Đã đặt '{resource.name}' và đã được duyệt.")
                else:
                    messages.success(request, f"Đã gửi yêu cầu đặt '{resource.name}', đang chờ duyệt.")
                return redirect("bookings:mine")
    else:
        form = BookingForm(initial=_initial_from_query(request))

    return render(request, "bookings/form.html", {"form": form, "resource": resource})


@login_required
def my_bookings(request):
    """Lượt đặt của tôi (FR-06): sắp diễn ra ở trên, lịch sử ở dưới."""
    now = timezone.now()
    mine = Booking.objects.filter(user=request.user).select_related("resource")
    upcoming = mine.filter(status__in=Booking.ACTIVE_STATUSES, end_at__gt=now).order_by("start_at")
    history = mine.exclude(pk__in=upcoming.values("pk")).order_by("-start_at")[:50]
    return render(request, "bookings/mine.html", {"upcoming": upcoming, "history": history})
