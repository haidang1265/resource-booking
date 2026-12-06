from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Người dùng hệ thống. Vai trò quyết định quyền (xem docs/PROJECT.md, mục 3)."""

    class Role(models.TextChoices):
        STAFF = "STAFF", "Nhân viên"
        APPROVER = "APPROVER", "Người duyệt"
        ADMIN = "ADMIN", "Quản trị"

    role = models.CharField("vai trò", max_length=10, choices=Role.choices, default=Role.STAFF)

    @property
    def is_approver(self) -> bool:
        return self.role in {self.Role.APPROVER, self.Role.ADMIN}

    @property
    def is_system_admin(self) -> bool:
        return self.role == self.Role.ADMIN
