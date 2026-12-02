from django.urls import path

from . import views

urlpatterns = [
    path("forecasts/", views.PublicForecastView.as_view(), name="forecasts"),
    path("staff/forecast-runs/", views.StaffRunsView.as_view(), name="staff-runs"),
    path("staff/forecast-runs/<int:pk>/", views.StaffRunDetailView.as_view(), name="staff-run-detail"),
    path("staff/forecast-runs/<int:pk>/series/", views.StaffRunSeriesView.as_view(), name="staff-run-series"),
    path("staff/models/", views.StaffModelsView.as_view(), name="staff-models"),
    path("staff/models/<str:version>/activate/", views.StaffModelActivateView.as_view(), name="staff-model-activate"),
    path("staff/models/<str:version>/metrics/", views.StaffModelMetricsView.as_view(), name="staff-model-metrics"),
    path("staff/training-jobs/", views.StaffTrainingView.as_view(), name="staff-training"),
]
