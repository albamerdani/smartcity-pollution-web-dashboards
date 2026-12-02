from django.contrib import admin

from .models import ForecastPoint, ForecastRun, TrainingJob


@admin.register(ForecastRun)
class ForecastRunAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "status", "trigger", "model_version", "origin", "points", "duration_ms")
    list_filter = ("status", "trigger")
    readonly_fields = [f.name for f in ForecastRun._meta.fields]


@admin.register(ForecastPoint)
class ForecastPointAdmin(admin.ModelAdmin):
    list_display = ("run", "node_name", "param", "timestamp", "horizon_hour", "value", "model_name", "release_status")
    list_filter = ("param", "release_status")
    search_fields = ("node_name",)
    raw_id_fields = ("run",)
    show_full_result_count = False


@admin.register(TrainingJob)
class TrainingJobAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "status", "source", "rows", "model_version", "activated")
    list_filter = ("status", "source")
