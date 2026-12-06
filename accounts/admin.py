from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Quản lý người dùng và vai trò qua trang quản trị (ADR-05)."""

    fieldsets = DjangoUserAdmin.fieldsets + (("Vai trò", {"fields": ("role",)}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (("Vai trò", {"fields": ("role",)}),)
    list_display = ("username", "first_name", "last_name", "email", "role", "is_active")
    list_filter = ("role", "is_active")
