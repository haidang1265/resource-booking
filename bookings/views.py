"""View đặt lịch. Mỏng: nhận yêu cầu, gọi bookings/services.py, hiển thị kết quả (ADR-09)."""

import datetime as dt

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from django.core.paginator import Paginator

from accounts.permissions import admin_required, approver_required
from resources.models import Resource

from .calendar import build_week, monday_of
from .forms import BookingForm
from .ics import build_ics
from .models import AuditLog, Booking
from .services import (
    BookingRuleError,
    approve_booking,
    SeriesRuleError,
    cancel_booking,
    create_booking,
    create_series,
    pending_for,
    reject_booking,
)


def _parse_date(value, default: dt.date) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return default


@login_required
def calendar_view(request, pk):
    """Lịch tuần của một tài nguyên (US-03)."""
    resource = get_object_or_404(Resource.objects.prefetch_related("opening_hours"), pk=pk, is_active=True)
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
            "today": today,
        },
    )


def _booking_rules() -> list[str]:
    """Các giới hạn đặt lịch, lấy từ cấu hình để form và quy tắc luôn khớp nhau."""

    def span(minutes: int) -> str:
        hours, rest = divmod(minutes, 60)
        return f"{hours} giờ" if rest == 0 else (f"{hours} giờ {rest} phút" if hours else f"{rest} phút")

    return [
        f"Mỗi lượt đặt dài từ {span(settings.BOOKING_MIN_MINUTES)} đến {span(settings.BOOKING_MAX_MINUTES)}.",
        f"Giờ bắt đầu và kết thúc theo bước {settings.BOOKING_STEP_MINUTES} phút.",
        f"Đặt trước tối đa {settings.BOOKING_MAX_ADVANCE_DAYS} ngày.",
        f"Mỗi người giữ tối đa {settings.BOOKING_MAX_ACTIVE_PER_USER} lượt còn hiệu lực cùng lúc; mỗi buổi của chuỗi lặp tính là một lượt.",
    ]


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
    resource = get_object_or_404(
        Resource.objects.prefetch_related("opening_hours"), pk=int(raw_pk), is_active=True
    )

    if request.method == "POST":
        form = BookingForm(request.POST)
        if form.is_valid():
            start, end = form.to_datetimes()
            purpose, weeks = form.cleaned_data["purpose"], form.cleaned_data["weeks"]
            try:
                if weeks > 1:
                    created = create_series(request.user, resource, start, end, purpose, weeks, now=timezone.now())
                else:
                    created = [create_booking(request.user, resource, start, end, purpose, now=timezone.now())]
            except SeriesRuleError as error:
                form.add_error(None, error.message)
                for line in error.lines:
                    form.add_error(None, line)
            except BookingRuleError as error:
                form.add_error(None, error.message)
            else:
                what = f"'{resource.name}'" if len(created) == 1 else f"'{resource.name}' {len(created)} buổi hằng tuần"
                if created[0].status == Booking.Status.APPROVED:
                    messages.success(request, f"Đã đặt {what} và đã được duyệt.")
                else:
                    messages.success(request, f"Đã gửi yêu cầu đặt {what}, đang chờ duyệt.")
                return redirect("bookings:mine")
    else:
        form = BookingForm(initial=_initial_from_query(request))

    return render(
        request,
        "bookings/form.html",
        {"form": form, "resource": resource, "rules": _booking_rules(), "max_weeks": settings.BOOKING_MAX_SERIES},
    )


@login_required
def my_bookings(request):
    """Lượt đặt của tôi (FR-06): sắp diễn ra ở trên, lịch sử ở dưới."""
    now = timezone.now()
    mine = Booking.objects.filter(user=request.user).select_related("resource", "series")
    upcoming = mine.filter(status__in=Booking.ACTIVE_STATUSES, end_at__gt=now).order_by("start_at")
    history = mine.exclude(pk__in=upcoming.values("pk")).order_by("-start_at")[:50]
    return render(request, "bookings/mine.html", {"upcoming": upcoming, "history": history, "now": now})


@require_GET
@login_required
def my_calendar_ics(request):
    """Xuất lịch của tôi ra file .ics (US-11): chỉ lượt của chính người dùng, đang chiếm chỗ và chưa kết thúc."""
    now = timezone.now()
    upcoming = (
        Booking.objects.filter(user=request.user, status__in=Booking.ACTIVE_STATUSES, end_at__gt=now)
        .select_related("resource")
        .order_by("start_at")
    )
    response = HttpResponse(build_ics(upcoming, now), content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="lich-dat-tai-nguyen.ics"'
    response["Cache-Control"] = "private, no-store"  # lịch cá nhân, không để proxy hay trình duyệt dùng chung giữ lại
    return response


def _display_name(user) -> str:
    # Cùng cách gọi với trang Chờ duyệt: họ tên nếu có, không thì tên đăng nhập.
    return user.get_full_name() or user.get_username()


def _run_decision(request, action, success_text, redirect_to, *args):
    """Chạy một thao tác duyệt/từ chối/hủy. Lỗi quyền thành 403 (do Django xử lý), lỗi quy tắc thành thông báo."""
    try:
        booking = action(request.user, *args)
    except Booking.DoesNotExist:
        raise Http404 from None
    except BookingRuleError as error:
        messages.error(request, error.message)
    else:
        messages.success(request, success_text(booking))
    return redirect(redirect_to)


@require_POST
@login_required
def cancel(request, pk):
    """Hủy lượt đặt (US-07, BR-08). Chỉ người đặt hoặc quản trị; quyền kiểm ở services."""
    return _run_decision(
        request,
        lambda user, booking_pk: cancel_booking(user, booking_pk, request.POST.get("reason", ""), now=timezone.now()),
        lambda booking: f"Đã hủy lượt đặt '{booking.resource.name}'.",
        "bookings:mine",
        pk,
    )


@approver_required
def pending(request):
    """Hàng chờ duyệt (US-06): các lượt chờ duyệt thuộc tài nguyên mà người xem phụ trách."""
    return render(request, "bookings/pending.html", {"queue": pending_for(request.user, timezone.now())})


@require_POST
@approver_required
def approve(request, pk):
    return _run_decision(
        request,
        lambda user, booking_pk: approve_booking(user, booking_pk, now=timezone.now()),
        lambda booking: f"Đã duyệt lượt đặt '{booking.resource.name}' của {_display_name(booking.user)}.",
        "bookings:pending",
        pk,
    )


@require_POST
@approver_required
def reject(request, pk):
    return _run_decision(
        request,
        lambda user, booking_pk: reject_booking(user, booking_pk, request.POST.get("reason", ""), now=timezone.now()),
        lambda booking: f"Đã từ chối lượt đặt '{booking.resource.name}' của {_display_name(booking.user)}.",
        "bookings:pending",
        pk,
    )


@admin_required
def audit_log(request):
    """Nhật ký thay đổi trạng thái, mới nhất trước. Chỉ quản trị xem được (BR-14)."""
    logs = AuditLog.objects.select_related("booking__resource", "actor")
    status = request.GET.get("status", "")
    if status in Booking.Status.values:
        logs = logs.filter(to_status=status)
    page = Paginator(logs, 25).get_page(request.GET.get("page"))
    return render(request, "bookings/audit.html", {"page": page, "status": status, "statuses": Booking.Status})
