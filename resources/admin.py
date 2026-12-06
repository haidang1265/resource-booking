from django.contrib import admin

from .models import OpeningHours, Resource


class OpeningHoursInline(admin.TabularInline):
    model = OpeningHours
    extra = 0
    max_num = 7  # mỗi thứ tối đa một khoảng giờ


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    """Quản lý tài nguyên và giờ mở cửa qua trang quản trị (ADR-05, US-02)."""

    list_display = ("name", "type", "capacity", "location", "requires_approval", "is_active")
    list_filter = ("type", "requires_approval", "is_active")
    search_fields = ("name", "location")
    filter_horizontal = ("approvers",)
    inlines = [OpeningHoursInline]
