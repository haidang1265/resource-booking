from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def home(request):
    """Trang chủ sau khi đăng nhập: hiển thị vai trò và việc người dùng được làm."""
    return render(request, "accounts/home.html")
