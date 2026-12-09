from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    path("new/", views.new_booking, name="new"),
    path("mine/", views.my_bookings, name="mine"),
    path("mine/calendar.ics", views.my_calendar_ics, name="calendar_ics"),
    path("pending/", views.pending, name="pending"),
    path("audit/", views.audit_log, name="audit"),
    path("<int:pk>/cancel/", views.cancel, name="cancel"),
    path("<int:pk>/approve/", views.approve, name="approve"),
    path("<int:pk>/reject/", views.reject, name="reject"),
]
