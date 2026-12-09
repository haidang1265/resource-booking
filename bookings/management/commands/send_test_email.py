"""Gửi một email thử để kiểm tra cấu hình SMTP trong `.env` (FR-08).

    python manage.py send_test_email dia-chi-cua-ban@gmail.com

Lệnh không bao giờ in mật khẩu. Khi lỗi, lệnh nói rõ nguyên nhân thường gặp thay vì in cả traceback.
"""

import smtplib
from email.utils import parseaddr

from django.conf import settings
from django.core.mail import EmailMessage
from django.core.mail.utils import DNS_NAME
from django.core.management.base import BaseCommand, CommandError


def _greeting_name() -> str:
    """Tên máy mà Django gửi trong lời chào EHLO (lấy từ tên máy tính)."""
    try:
        return repr(str(DNS_NAME))
    except Exception as error:  # noqa: BLE001 - chỉ để chẩn đoán
        return f"(không đọc được: {error.__class__.__name__})"


class Command(BaseCommand):
    help = "Gửi một email thử tới địa chỉ cho trước để kiểm tra cấu hình email."

    def add_arguments(self, parser):
        parser.add_argument("to", help="Địa chỉ nhận email thử.")

    def handle(self, *args, **options):
        to = options["to"].strip()
        if "@" not in parseaddr(to)[1]:
            raise CommandError(f"'{to}' không phải địa chỉ email hợp lệ.")

        backend = settings.EMAIL_BACKEND
        is_smtp = backend.endswith("smtp.EmailBackend")
        if is_smtp:
            tls = "TLS" if settings.EMAIL_USE_TLS else "không mã hóa"
            self.stdout.write(
                f"Gửi qua SMTP {settings.EMAIL_HOST}:{settings.EMAIL_PORT} ({tls}), "
                f"tài khoản: {settings.EMAIL_HOST_USER or '(không đăng nhập)'}, "
                f"người gửi: {settings.DEFAULT_FROM_EMAIL}"
            )
            self.stdout.write(f"Tên máy dùng khi chào máy chủ: {_greeting_name()}; thời gian chờ: {settings.EMAIL_TIMEOUT} giây")
            password = settings.EMAIL_HOST_PASSWORD
            self.stdout.write(f"Mật khẩu: {f'đã đặt ({len(password)} ký tự)' if password else 'CHƯA ĐẶT'}")
            if settings.EMAIL_HOST_USER and not password:
                self.stdout.write(self.style.WARNING("EMAIL_HOST_PASSWORD đang trống nên sẽ không đăng nhập được."))
        else:
            self.stdout.write(self.style.WARNING(f"EMAIL_BACKEND là {backend}, không phải SMTP."))

        message = EmailMessage(
            subject="[Đặt lịch] Email thử",
            body="Nếu bạn đọc được thư này thì cấu hình email của hệ thống đặt lịch tài nguyên hoạt động.\n",
            to=[to],
        )
        try:
            sent = message.send(fail_silently=False)
        except smtplib.SMTPAuthenticationError:
            raise CommandError(
                "Máy chủ từ chối đăng nhập. Kiểm tra EMAIL_HOST_USER và EMAIL_HOST_PASSWORD "
                "(Gmail cần mật khẩu ứng dụng 16 ký tự, không phải mật khẩu đăng nhập thường)."
            ) from None
        except (smtplib.SMTPException, OSError) as error:
            # Thông báo lỗi của máy chủ hoặc hệ điều hành không chứa mật khẩu; in ra để biết nguyên nhân thật.
            raise CommandError(
                f"Không gửi được qua {settings.EMAIL_HOST}:{settings.EMAIL_PORT}: "
                f"{error.__class__.__name__}: {error}. "
                "Kiểm tra EMAIL_HOST, EMAIL_PORT, EMAIL_USE_TLS và kết nối mạng "
                "(cổng 587 đi với EMAIL_USE_TLS=true)."
            ) from None

        if not is_smtp:
            self.stdout.write(self.style.WARNING("Email chỉ được in hoặc lưu tạm, không gửi ra ngoài."))
        elif sent:
            self.stdout.write(self.style.SUCCESS(f"Đã gửi tới {to}. Kiểm tra hộp thư đến và cả thư rác."))
        else:
            raise CommandError("Máy chủ nhận lệnh nhưng không gửi thư nào.")
