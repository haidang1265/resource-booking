from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from bookings.models import Booking
from bookings.services import pending_for

from .forms import ProfileForm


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


@login_required
def profile(request):
    """Hồ sơ cá nhân: người dùng tự đặt email nhận thông báo. Chỉ sửa được hồ sơ của chính mình."""
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        if user.email:
            messages.success(request, f"Đã lưu. Thông báo duyệt và từ chối sẽ gửi tới {user.email}.")
        else:
            messages.success(request, "Đã xóa email. Bạn sẽ không nhận thư thông báo.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"form": form})
