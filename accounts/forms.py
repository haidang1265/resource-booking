from django import forms

from .models import User


class ProfileForm(forms.ModelForm):
    """Người dùng tự thêm, sửa hoặc xóa email nhận thông báo của mình (FR-08). Để trống nghĩa là không nhận thư."""

    email = forms.EmailField(
        label="Email nhận thông báo",
        required=False,
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "ten@congty.vn"}),
        help_text="Hệ thống gửi thư khi lượt đặt của bạn được duyệt hoặc bị từ chối. Để trống nếu không muốn nhận thư.",
    )

    class Meta:
        model = User
        fields = ["email"]

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()
