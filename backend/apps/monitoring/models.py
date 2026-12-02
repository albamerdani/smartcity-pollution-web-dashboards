"""
Read-only mirrors of the tables owned by the ingestion service
(smart_city_schema). `managed = False`: Django never creates or alters them,
and `ReadOnlyModel` refuses writes so this application cannot modify sensor
data by accident. Grant the web application's database role SELECT only.
"""
from django.conf import settings
from django.db import models


def schema_table(table: str) -> str:
    return f'"{settings.SMART_CITY_SCHEMA}"."{table}"'


class ReadOnlyError(RuntimeError):
    pass


class ReadOnlyModel(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        raise ReadOnlyError(f"{type(self).__name__} is read-only in the web application")

    def delete(self, *args, **kwargs):
        raise ReadOnlyError(f"{type(self).__name__} is read-only in the web application")


class City(ReadOnlyModel):
    id = models.BigAutoField(primary_key=True)
    city_name = models.TextField(unique=True)
    country_name = models.TextField()

    class Meta:
        managed = False
        db_table = schema_table("cities")
        verbose_name_plural = "cities"

    def __str__(self):
        return self.city_name


class Location(ReadOnlyModel):
    id = models.BigAutoField(primary_key=True)
    city = models.ForeignKey(City, null=True, on_delete=models.DO_NOTHING, db_column="city_id")
    location_name = models.TextField()
    latitude = models.FloatField(null=True)
    longitude = models.FloatField(null=True)
    elevation_m = models.FloatField(null=True)
    description = models.TextField(null=True)

    class Meta:
        managed = False
        db_table = schema_table("locations")

    def __str__(self):
        return self.location_name


class Gateway(ReadOnlyModel):
    id = models.BigAutoField(primary_key=True)
    gateway_name = models.TextField(unique=True)
    gateway_eui = models.TextField(null=True)
    gateway_type = models.TextField(null=True)

    class Meta:
        managed = False
        db_table = schema_table("gateways")


class Node(ReadOnlyModel):
    id = models.BigAutoField(primary_key=True)
    node_name = models.TextField(unique=True)
    node_external_id = models.TextField(null=True)
    node_type = models.TextField()
    communication_type = models.TextField()
    location = models.ForeignKey(Location, null=True, on_delete=models.DO_NOTHING, db_column="location_id")
    gateway = models.ForeignKey(Gateway, null=True, on_delete=models.DO_NOTHING, db_column="gateway_id")
    microcontroller_model = models.TextField(null=True)
    firmware_version = models.TextField(null=True)
    script_version = models.TextField(null=True)
    identical_sensor_suite = models.BooleanField(default=True)
    active = models.BooleanField(default=True)
    installed_at = models.DateTimeField(null=True)
    removed_at = models.DateTimeField(null=True)
    meta = models.JSONField(null=True)
    notes = models.TextField(null=True)

    class Meta:
        managed = False
        db_table = schema_table("nodes")
        ordering = ["node_name"]

    def __str__(self):
        return self.node_name


class IngestEvent(ReadOnlyModel):
    id = models.UUIDField(primary_key=True)
    ingested_at = models.DateTimeField()
    node = models.ForeignKey(Node, null=True, on_delete=models.DO_NOTHING, db_column="node_id")
    node_name = models.TextField(null=True)
    source_type = models.TextField()
    event_time = models.DateTimeField(null=True)
    api_endpoint = models.TextField(null=True)
    http_status_code = models.IntegerField(null=True)
    parse_status = models.TextField()
    parse_error = models.TextField(null=True)

    class Meta:
        managed = False
        db_table = schema_table("ingest_events")
        ordering = ["-ingested_at"]


class Measurement(ReadOnlyModel):
    """environmental_measurements (TimescaleDB hypertable; PK (measured_at, id))."""

    measured_at = models.DateTimeField()
    id = models.BigAutoField(primary_key=True)
    ingest = models.ForeignKey(IngestEvent, null=True, on_delete=models.DO_NOTHING, db_column="ingest_id")
    node = models.ForeignKey(Node, on_delete=models.DO_NOTHING, db_column="node_id", related_name="measurements")
    source_type = models.TextField()
    received_at = models.DateTimeField(null=True)
    temperature_c = models.FloatField(null=True)
    humidity_pct = models.FloatField(null=True)
    bmp_temperature_c = models.FloatField(null=True)
    pressure_hpa = models.FloatField(null=True)
    uv_digital_raw = models.SmallIntegerField(null=True)
    uv_digital_state = models.TextField(null=True)
    uv_raw = models.IntegerField(null=True)
    uv_voltage = models.FloatField(null=True)
    uv_index_estimate = models.FloatField(null=True)
    rain_digital_raw = models.SmallIntegerField(null=True)
    rain_digital_state = models.TextField(null=True)
    rain_raw = models.IntegerField(null=True)
    rain_voltage = models.FloatField(null=True)
    sound_raw = models.IntegerField(null=True)
    sound_voltage = models.FloatField(null=True)
    sound_index = models.IntegerField(null=True)
    pm25_ug_m3 = models.FloatField(null=True)
    pm10_ug_m3 = models.FloatField(null=True)
    latitude = models.FloatField(null=True)
    longitude = models.FloatField(null=True)
    altitude_m = models.FloatField(null=True)
    rssi = models.FloatField(null=True)
    snr = models.FloatField(null=True)

    class Meta:
        managed = False
        db_table = schema_table("environmental_measurements")
        ordering = ["-measured_at"]
