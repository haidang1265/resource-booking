from django.contrib import admin

from .models import AuditLog, Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    """Chỉ để xem. Thêm hoặc sửa lượt đặt phải đi qua bookings/services.py,
    nếu không sẽ vượt qua các quy tắc nghiệp vụ (giờ mở cửa, hạn mức, nhật ký)."""

    list_display = ("resource", "user", "start_at", "end_at", "status")
    list_filter = ("status", "resource")
    date_hierarchy = "start_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Nhật ký chỉ để xem (BR-14)."""

    list_display = ("at", "booking", "actor", "from_status", "to_status")
    list_filter = ("to_status",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
