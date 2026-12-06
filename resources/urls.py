from django.urls import path

from bookings.views import calendar_view

from . import views

app_name = "resources"

urlpatterns = [
    path("", views.resource_list, name="list"),
    # Lịch tuần thuộc tài nguyên nên đặt dưới /resources/, view nằm ở app bookings.
    path("<int:pk>/calendar/", calendar_view, name="calendar"),
]
