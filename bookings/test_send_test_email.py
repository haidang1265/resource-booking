"""Test lệnh `send_test_email` kiểm tra cấu hình SMTP."""

from io import StringIO
from smtplib import SMTPAuthenticationError, SMTPConnectError
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

SMTP = "django.core.mail.backends.smtp.EmailBackend"
SECRET = "mat-khau-ung-dung-bi-mat"


def run(address="nguoi@example.com"):
    out = StringIO()
    call_command("send_test_email", address, stdout=out)
    return out.getvalue()


@override_settings(EMAIL_HOST="smtp.example.com", EMAIL_PORT=587, EMAIL_USE_TLS=True,
                   EMAIL_HOST_USER="gui@example.com", EMAIL_HOST_PASSWORD=SECRET,
                   DEFAULT_FROM_EMAIL="gui@example.com")
class SendTestEmailTests(SimpleTestCase):
    @override_settings(EMAIL_BACKEND=SMTP)
    def test_smtp_success_reports_settings_without_password(self):
        with mock.patch("django.core.mail.EmailMessage.send", return_value=1) as send:
            output = run()
        send.assert_called_once_with(fail_silently=False)
        for text in ("smtp.example.com:587", "TLS", "gui@example.com", "Đã gửi tới nguoi@example.com"):
            self.assertIn(text, output)
        self.assertNotIn(SECRET, output)

    def test_message_goes_to_the_given_address(self):
        run("nguoi@example.com")  # backend của test là bộ nhớ, nên có thể đọc outbox
        (message,) = mail.outbox
        self.assertEqual(message.to, ["nguoi@example.com"])
        self.assertEqual(message.subject, "[Đặt lịch] Email thử")

    def test_non_smtp_backend_warns_that_nothing_left_the_machine(self):
        self.assertIn("không gửi ra ngoài", run())
        self.assertIn("không phải SMTP", run())

    def test_invalid_address_is_rejected_before_sending(self):
        with self.assertRaisesMessage(CommandError, "không phải địa chỉ email hợp lệ"):
            run("khong-phai-email")
        self.assertEqual(mail.outbox, [])

    @override_settings(EMAIL_BACKEND=SMTP)
    def test_wrong_password_gives_gmail_hint_and_hides_password(self):
        error = SMTPAuthenticationError(535, f"bad credentials {SECRET}".encode())
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=error):
            with self.assertRaises(CommandError) as raised:
                run()
        self.assertIn("mật khẩu ứng dụng", str(raised.exception))
        self.assertNotIn(SECRET, str(raised.exception))

    @override_settings(EMAIL_BACKEND=SMTP)
    def test_unreachable_server_names_host_and_port(self):
        for error in (SMTPConnectError(421, "x"), ConnectionRefusedError(111, "refused"), TimeoutError()):
            with mock.patch("django.core.mail.EmailMessage.send", side_effect=error):
                with self.assertRaises(CommandError) as raised:
                    run()
            self.assertIn("smtp.example.com:587", str(raised.exception))
            self.assertNotIn(SECRET, str(raised.exception))

    @override_settings(EMAIL_BACKEND=SMTP)
    def test_zero_messages_sent_is_an_error(self):
        with mock.patch("django.core.mail.EmailMessage.send", return_value=0):
            with self.assertRaisesMessage(CommandError, "không gửi thư nào"):
                run()
