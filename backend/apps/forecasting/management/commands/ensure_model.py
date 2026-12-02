from django.conf import settings
from django.core.management.base import BaseCommand

from apps.forecasting.services import ml_bridge, training_service


class Command(BaseCommand):
    help = "Train the bootstrap model if the registry is empty (used at container start)."

    def handle(self, *args, **opts):
        registry = ml_bridge.registry()
        version = registry.active_version()
        if version:
            try:
                registry.load(version)
                self.stdout.write(f"active model {version} verified ({settings.ML_ARTIFACTS_DIR})")
                return
            except Exception as exc:
                self.stderr.write(f"active model {version} failed verification: {exc}")
        self.stdout.write("no usable model; training the bootstrap model (takes a few minutes)")
        job = training_service.execute_training(training_service.request_training(source="hourly-csv"))
        self.stdout.write(job.log)
