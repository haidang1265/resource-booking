"""Định tuyến gốc của dự án. Các app tự khai báo đường dẫn của mình."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("resources/", include("resources.urls")),
    path("bookings/", include("bookings.urls")),
    path("", include("accounts.urls")),
]
