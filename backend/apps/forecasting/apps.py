from django.apps import AppConfig


class ForecastingConfig(AppConfig):
    name = "apps.forecasting"
    label = "forecasting"
    verbose_name = "ML forecasting"
    default_auto_field = "django.db.models.BigAutoField"
