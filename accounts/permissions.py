"""Kiểm tra quyền theo vai trò ở máy chủ (NFR-02).

Không dựa vào việc ẩn nút trên giao diện: mọi view cần quyền riêng đều
được bọc bằng các decorator dưới đây, nên gọi trực tiếp đường dẫn cũng bị chặn.
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .models import User


def role_required(*roles):
    """Chỉ cho người dùng đã đăng nhập có vai trò nằm trong `roles`.

    - Chưa đăng nhập: chuyển tới trang đăng nhập.
    - Đã đăng nhập nhưng sai vai trò: trả về 403.
    """
    allowed = set(roles)

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.role not in allowed:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


approver_required = role_required(User.Role.APPROVER, User.Role.ADMIN)
admin_required = role_required(User.Role.ADMIN)
