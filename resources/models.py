from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Resource(models.Model):
    """Tài nguyên dùng chung có thể đặt lịch: phòng họp, thiết bị, xe."""

    class Type(models.TextChoices):
        ROOM = "ROOM", "Phòng"
        EQUIPMENT = "EQUIPMENT", "Thiết bị"
        VEHICLE = "VEHICLE", "Xe"

    name = models.CharField("tên", max_length=100, unique=True)
    type = models.CharField("loại", max_length=10, choices=Type.choices, default=Type.ROOM)
    capacity = models.PositiveIntegerField("sức chứa", null=True, blank=True)
    location = models.CharField("vị trí", max_length=150, blank=True)
    description = models.TextField("mô tả", blank=True)
    requires_approval = models.BooleanField(
        "cần duyệt", default=True, help_text="Tắt để lượt đặt vào thẳng trạng thái đã duyệt (BR-11)."
    )
    is_active = models.BooleanField("đang hoạt động", default=True, help_text="Bỏ chọn để tạm ngưng nhận đặt.")
    approvers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name="người duyệt phụ trách",
        related_name="approver_of",
        blank=True,
        limit_choices_to={"role__in": ["APPROVER", "ADMIN"]},
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "tài nguyên"
        verbose_name_plural = "tài nguyên"

    def __str__(self) -> str:
        return self.name


class OpeningHours(models.Model):
    """Giờ mở cửa của tài nguyên theo thứ trong tuần (BR-04). Mỗi thứ tối đa một khoảng giờ."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Thứ Hai"
        TUESDAY = 1, "Thứ Ba"
        WEDNESDAY = 2, "Thứ Tư"
        THURSDAY = 3, "Thứ Năm"
        FRIDAY = 4, "Thứ Sáu"
        SATURDAY = 5, "Thứ Bảy"
        SUNDAY = 6, "Chủ Nhật"

    resource = models.ForeignKey(Resource, on_delete=models.CASCADE, related_name="opening_hours")
    weekday = models.PositiveSmallIntegerField("thứ", choices=Weekday.choices)
    open_time = models.TimeField("giờ mở")
    close_time = models.TimeField("giờ đóng")

    class Meta:
        ordering = ["resource", "weekday"]
        verbose_name = "giờ mở cửa"
        verbose_name_plural = "giờ mở cửa"
        constraints = [
            models.UniqueConstraint(fields=["resource", "weekday"], name="opening_hours_one_per_weekday"),
            models.CheckConstraint(condition=Q(close_time__gt=F("open_time")), name="opening_hours_close_after_open"),
        ]

    def __str__(self) -> str:
        return f"{self.resource} · {self.get_weekday_display()} {self.open_time:%H:%M}–{self.close_time:%H:%M}"
