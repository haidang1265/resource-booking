"""
Cấu hình Django cho hệ thống đặt lịch tài nguyên chung.

Mọi giá trị nhạy cảm hoặc thay đổi theo máy đọc từ biến môi trường
(hoặc từ tệp .env ở thư mục gốc, không đưa vào Git). Xem .env.example.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path: Path) -> None:
    """Đọc tệp .env đơn giản (KEY=VALUE) vào os.environ, không ghi đè biến đã có."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(BASE_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


DEBUG = env_bool("DEBUG", False)

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        # Chỉ dùng khi phát triển cục bộ; không bao giờ dùng khi DEBUG tắt.
        SECRET_KEY = "dev-only-insecure-key-do-not-use-in-production"
    else:
        raise ImproperlyConfigured(
            "Thiếu biến môi trường SECRET_KEY. Sao chép .env.example thành .env và điền giá trị."
        )

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
if DEBUG and not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ["localhost", "127.0.0.1"]


# Ứng dụng

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",  # ràng buộc loại trừ chống trùng lịch (ADR-03)
    "accounts",
    "resources",
    "bookings",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Cơ sở dữ liệu: PostgreSQL (ADR-01, ADR-03)

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "resource_booking"),
        "USER": os.environ.get("DB_USER", "postgres"),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", "localhost"),
        "PORT": os.environ.get("DB_PORT", "5432"),
    }
}


# Người dùng tùy biến có vai trò (ADR-06). Phải khai báo trước migration đầu tiên.

AUTH_USER_MODEL = "accounts.User"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:home"
LOGOUT_REDIRECT_URL = "accounts:login"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# Ngôn ngữ và múi giờ (ADR-02): USE_TZ bật nên cơ sở dữ liệu lưu UTC,
# TIME_ZONE chỉ quyết định cách hiển thị và nhập theo giờ Việt Nam.

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True


# Email: mặc định in ra console khi phát triển, đổi bằng biến môi trường khi cần SMTP.

EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "dat-lich@example.invalid")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "false").lower() == "true"
# Máy chủ SMTP treo không được giữ yêu cầu duyệt quá lâu (email gửi ngay trong yêu cầu, xem ADR-12).
EMAIL_TIMEOUT = 10
# Địa chỉ gốc của hệ thống, dùng làm liên kết trong email.
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000")


# Quy tắc đặt lịch (docs/PROJECT.md, mục 7). Đổi giá trị ở đây, không sửa trong mã nghiệp vụ.

BOOKING_STEP_MINUTES = 15  # BR-05: bước thời gian
BOOKING_MIN_MINUTES = 30  # BR-05: thời lượng tối thiểu
BOOKING_MAX_MINUTES = 240  # BR-05: thời lượng tối đa (4 giờ)
BOOKING_MAX_ADVANCE_DAYS = 30  # BR-06: đặt trước tối đa
BOOKING_MAX_ACTIVE_PER_USER = 5  # BR-07: số lượt đang hoạt động tối đa mỗi người
BOOKING_MAX_SERIES = 5  # BR-17: số buổi tối đa của một chuỗi đặt lặp hàng tuần (khớp với 30 ngày đặt trước)


# Tệp tĩnh

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]  # app.css và font nhúng

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
