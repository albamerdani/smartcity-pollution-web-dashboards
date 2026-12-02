from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from apps.core import views as core_views

admin.site.site_header = "SmartCity Pollution — Administrata"
admin.site.site_title = "SmartCity Pollution"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("health/", core_views.health_live),
    path("health/ready/", core_views.health_ready),
    path("api/schema/", SpectacularAPIView.as_view(), name="openapi-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="openapi-schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="openapi-schema"), name="redoc"),
    path("api/v1/", include("apps.core.api.urls")),
    path("api/v1/", include("apps.monitoring.api.urls")),
    path("api/v1/", include("apps.forecasting.api.urls")),
    path("api/v1/", include("apps.realtime.api.urls")),
    path("api/v1/auth/", include("apps.accounts.api.urls")),
]
