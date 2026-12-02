from django.urls import path

from . import views

urlpatterns = [
    path("live/stream/", views.live_stream, name="live-stream"),
    path("live/latest/", views.LatestView.as_view(), name="live-latest"),
    path("staff/status/", views.StatusView.as_view(), name="staff-status"),
]
