# MQTT was removed: readings reach the web app only through the database.
from django.db import migrations, models


def mqtt_to_database(apps, schema_editor):
    ForecastRun = apps.get_model("forecasting", "ForecastRun")
    ForecastRun.objects.filter(trigger="mqtt").update(trigger="database")


class Migration(migrations.Migration):
    dependencies = [("forecasting", "0001_initial")]

    operations = [
        migrations.RunPython(mqtt_to_database, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="forecastrun",
            name="trigger",
            field=models.CharField(
                choices=[("schedule", "Schedule"), ("database", "New database reading"),
                         ("manual", "Requested by staff")],
                default="schedule", max_length=12),
        ),
    ]
