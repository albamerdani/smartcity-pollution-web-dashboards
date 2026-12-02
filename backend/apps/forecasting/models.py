"""Forecast storage — owned by this application (schema `webapp`).

Model *files* live in the filesystem registry (ml_forecast/artifacts); these
tables record what was run, when, by whom, and the predicted values.
"""
from django.conf import settings
from django.db import models


class JobStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    SUCCEEDED = "succeeded", "Succeeded"
    FAILED = "failed", "Failed"


class ForecastRun(models.Model):
    class Trigger(models.TextChoices):
        SCHEDULE = "schedule", "Schedule"
        DATABASE = "database", "New database reading"
        MANUAL = "manual", "Requested by staff"

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=JobStatus.choices, default=JobStatus.QUEUED, db_index=True)
    trigger = models.CharField(max_length=12, choices=Trigger.choices, default=Trigger.SCHEDULE)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    model_version = models.CharField(max_length=100, blank=True, help_text="Empty = active model at run time")
    origin = models.DateTimeField(null=True, blank=True, db_index=True,
                                  help_text="Last observed hour the forecast starts from")
    history_days = models.PositiveIntegerField(default=21)
    points = models.PositiveIntegerField(default=0)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    aliases = models.JSONField(default=dict, blank=True)
    eligibility = models.JSONField(default=list, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"ForecastRun {self.pk} [{self.status}]"


class ForecastPoint(models.Model):
    run = models.ForeignKey(ForecastRun, on_delete=models.CASCADE, related_name="forecast_points")
    node_name = models.CharField(max_length=200)
    param = models.CharField(max_length=20, help_text="Canonical key: pm25, pm10, temperature …")
    target = models.CharField(max_length=30, help_text="Model target column, e.g. pm25_ugm3")
    timestamp = models.DateTimeField(help_text="Predicted hour (aware)")
    horizon_hour = models.PositiveSmallIntegerField()
    value = models.FloatField()
    lower_80 = models.FloatField(null=True)
    upper_80 = models.FloatField(null=True)
    lower_95 = models.FloatField(null=True)
    upper_95 = models.FloatField(null=True)
    model_name = models.CharField(max_length=40)
    release_status = models.CharField(max_length=30)

    class Meta:
        indexes = [
            models.Index(fields=["node_name", "param", "timestamp"]),
            models.Index(fields=["run", "horizon_hour"]),
        ]

    def __str__(self):
        return f"{self.node_name} {self.param} @ {self.timestamp:%Y-%m-%d %H:%M}"


class TrainingJob(models.Model):
    class Source(models.TextChoices):
        DATABASE = "db", "Database history"
        BOOTSTRAP = "hourly-csv", "Bundled dataset (bootstrap)"

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=JobStatus.choices, default=JobStatus.QUEUED, db_index=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.DATABASE)
    history_days = models.PositiveIntegerField(default=180)
    activate = models.BooleanField(default=True)
    rows = models.PositiveIntegerField(null=True, blank=True)
    sensors = models.JSONField(default=list, blank=True)
    model_version = models.CharField(max_length=100, blank=True)
    activated = models.BooleanField(default=False)
    log = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"TrainingJob {self.pk} [{self.status}]"
