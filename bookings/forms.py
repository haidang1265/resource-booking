from datetime import datetime

from django import forms
from django.conf import settings
from django.utils import timezone


class BookingForm(forms.Form):
    """Form đặt lịch. Chỉ kiểm tra dạng dữ liệu; mọi quy tắc nghiệp vụ nằm ở bookings/services.py."""

    # Phải đặt format ISO, nếu không trình duyệt không hiểu giá trị điền sẵn của ô type="date"/"time".
    date = forms.DateField(label="Ngày", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    start_time = forms.TimeField(
        label="Giờ bắt đầu", widget=forms.TimeInput(attrs={"type": "time", "step": 900}, format="%H:%M")
    )
    end_time = forms.TimeField(
        label="Giờ kết thúc", widget=forms.TimeInput(attrs={"type": "time", "step": 900}, format="%H:%M")
    )
    purpose = forms.CharField(label="Mục đích", max_length=200, required=False)
    weeks = forms.IntegerField(
        label="Số buổi (lặp hàng tuần)",
        required=False,
        min_value=1,
        max_value=settings.BOOKING_MAX_SERIES,
        initial=1,
        widget=forms.NumberInput(attrs={"min": 1, "max": settings.BOOKING_MAX_SERIES}),
    )

    def clean_weeks(self) -> int:
        """Để trống hoặc 1 nghĩa là chỉ đặt một lần."""
        return self.cleaned_data.get("weeks") or 1

    def to_datetimes(self) -> tuple[datetime, datetime]:
        """Ghép ngày và giờ nhập thành thời điểm có múi giờ Việt Nam (BR-13)."""
        tz = timezone.get_current_timezone()
        day = self.cleaned_data["date"]
        start = datetime.combine(day, self.cleaned_data["start_time"]).replace(tzinfo=tz)
        end = datetime.combine(day, self.cleaned_data["end_time"]).replace(tzinfo=tz)
        return start, end
