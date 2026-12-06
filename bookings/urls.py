from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    path("new/", views.new_booking, name="new"),
    path("mine/", views.my_bookings, name="mine"),
]
