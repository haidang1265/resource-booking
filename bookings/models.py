from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import F, Func, Q

from resources.models import Resource


class TsTzRange(Func):
    """Hàm TSTZRANGE(bắt đầu, kết thúc, '[)') của PostgreSQL, dùng trong ràng buộc loại trừ."""

    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Booking(models.Model):
    """Một lượt đặt tài nguyên. Khoảng thời gian là nửa mở [start_at, end_at) (BR-01)."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Chờ duyệt"
        APPROVED = "APPROVED", "Đã duyệt"
        REJECTED = "REJECTED", "Từ chối"
        CANCELLED = "CANCELLED", "Đã hủy"

    # Chỉ hai trạng thái này chiếm chỗ (BR-03).
    ACTIVE_STATUSES = (Status.PENDING, Status.APPROVED)

    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="bookings", verbose_name="tài nguyên")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings", verbose_name="người đặt"
    )
    start_at = models.DateTimeField("bắt đầu")
    end_at = models.DateTimeField("kết thúc")
    purpose = models.CharField("mục đích", max_length=200, blank=True)
    status = models.CharField("trạng thái", max_length=10, choices=Status.choices, default=Status.PENDING)

    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="decided_bookings",
        verbose_name="người quyết định",
    )
    decided_at = models.DateTimeField("thời điểm quyết định", null=True, blank=True)
    decision_reason = models.TextField("lý do", blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at"]
        verbose_name = "lượt đặt"
        verbose_name_plural = "lượt đặt"
        indexes = [models.Index(fields=["resource", "start_at"], name="booking_resource_start_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(end_at__gt=F("start_at")), name="booking_end_after_start"),
            # Chống trùng lịch ở cơ sở dữ liệu (ADR-03): cùng tài nguyên, khoảng [) giao nhau,
            # chỉ xét lượt chờ duyệt hoặc đã duyệt. Cần tiện ích btree_gist (xem migration).
            ExclusionConstraint(
                name="booking_no_overlap",
                expressions=[
                    (TsTzRange("start_at", "end_at", RangeBoundary()), RangeOperators.OVERLAPS),
                    ("resource", RangeOperators.EQUAL),
                ],
                condition=Q(status__in=["PENDING", "APPROVED"]),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.resource} {self.start_at:%d/%m %H:%M}–{self.end_at:%H:%M} ({self.get_status_display()})"

    @property
    def occupies_slot(self) -> bool:
        return self.status in self.ACTIVE_STATUSES
