from django.urls import path

from . import views

urlpatterns = [
    path("config/", views.PublicConfigView.as_view(), name="public-config"),
]
