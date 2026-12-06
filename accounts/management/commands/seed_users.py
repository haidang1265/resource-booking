"""Tạo người dùng mẫu cho ba vai trò (NFR-06).

Dữ liệu hoàn toàn là dữ liệu giả để phát triển và demo. Chạy nhiều lần vẫn an toàn:
lệnh cập nhật người dùng đã có thay vì tạo trùng.

    python manage.py seed_users
    python manage.py seed_users --password "mật-khẩu-của-bạn"
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User

# Mật khẩu giả, chỉ được dùng khi DEBUG bật. Khi DEBUG tắt phải truyền --password.
DEMO_PASSWORD = "Demo@12345"

SAMPLE_USERS = [
    ("admin", "Quản trị viên", User.Role.ADMIN),
    ("duyet1", "Người duyệt Một", User.Role.APPROVER),
    ("nhanvien1", "Nhân viên Một", User.Role.STAFF),
    ("nhanvien2", "Nhân viên Hai", User.Role.STAFF),
]


class Command(BaseCommand):
    help = "Tạo hoặc cập nhật người dùng mẫu cho ba vai trò: quản trị, người duyệt, nhân viên."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Mật khẩu đặt cho mọi người dùng mẫu.")

    def handle(self, *args, **options):
        password = options["password"] or (DEMO_PASSWORD if settings.DEBUG else None)
        if not password:
            raise CommandError("DEBUG đang tắt: hãy truyền --password để đặt mật khẩu cho người dùng mẫu.")

        for username, full_name, role in SAMPLE_USERS:
            user, created = User.objects.get_or_create(username=username)
            user.first_name = full_name
            user.email = f"{username}@demo.local"
            user.role = role
            is_admin = role == User.Role.ADMIN
            user.is_staff = is_admin  # được vào trang quản trị Django
            user.is_superuser = is_admin
            user.set_password(password)
            user.save()
            self.stdout.write(f"{'Đã tạo' if created else 'Đã cập nhật'}: {username} ({user.get_role_display()})")
