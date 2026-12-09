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


class BookingSeries(models.Model):
    """Một chuỗi đặt lặp hàng tuần (BR-12, BR-17). Mỗi buổi vẫn là một `Booking` riêng (ADR-07)."""

    occurrences = models.PositiveSmallIntegerField("số buổi")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "chuỗi đặt lặp"
        verbose_name_plural = "chuỗi đặt lặp"

    def __str__(self) -> str:
        return f"Chuỗi #{self.pk}: {self.occurrences} buổi hằng tuần"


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
    series = models.ForeignKey(
        BookingSeries, on_delete=models.PROTECT, null=True, blank=True, related_name="bookings", verbose_name="chuỗi"
    )
    series_index = models.PositiveSmallIntegerField("buổi thứ", null=True, blank=True)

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


class AuditLog(models.Model):
    """Nhật ký thay đổi trạng thái (BR-14). Chỉ thêm, không sửa: mỗi dòng ghi một lần chuyển trạng thái.

    Dòng được ghi trong cùng giao dịch với thay đổi trạng thái (xem bookings/services.py), nên hoặc cả hai
    cùng có hiệu lực, hoặc cả hai cùng bị hủy. `from_status` rỗng nghĩa là lượt đặt vừa được tạo.
    """

    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name="audit_logs", verbose_name="lượt đặt")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="audit_logs",
        verbose_name="người thực hiện",
    )
    from_status = models.CharField("từ trạng thái", max_length=10, choices=Booking.Status.choices, blank=True)
    to_status = models.CharField("sang trạng thái", max_length=10, choices=Booking.Status.choices)
    reason = models.TextField("lý do", blank=True)
    at = models.DateTimeField("thời điểm")

    class Meta:
        ordering = ["-at", "-id"]
        verbose_name = "nhật ký"
        verbose_name_plural = "nhật ký"
        indexes = [models.Index(fields=["-at"], name="auditlog_at_idx")]

    def __str__(self) -> str:
        return f"{self.at:%d/%m/%Y %H:%M} lượt #{self.booking_id}: {self.from_status or '∅'} → {self.to_status}"

    @property
    def action_label(self) -> str:
        """Tên thao tác để hiển thị: tạo, duyệt, từ chối hoặc hủy."""
        if not self.from_status:
            return "Tạo lượt đặt" if self.to_status == Booking.Status.PENDING else "Tạo lượt đặt (tự duyệt)"
        return {"APPROVED": "Duyệt", "REJECTED": "Từ chối", "CANCELLED": "Hủy"}[self.to_status]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Nhật ký chỉ được thêm, không được sửa.")
        super().save(*args, **kwargs)
