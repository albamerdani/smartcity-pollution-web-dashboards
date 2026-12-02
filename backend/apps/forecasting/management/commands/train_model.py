from django.core.management.base import BaseCommand, CommandError

from apps.forecasting.models import JobStatus, TrainingJob
from apps.forecasting.services import training_service


class Command(BaseCommand):
    help = "Train a new model version synchronously (database history or bundled bootstrap dataset)."

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=["db", "hourly-csv"], default="db")
        parser.add_argument("--days", type=int, default=None)
        parser.add_argument("--no-activate", action="store_true")

    def handle(self, *args, **opts):
        job = training_service.request_training(None, opts["source"], opts["days"], not opts["no_activate"])
        job = training_service.execute_training(job)
        self.stdout.write(job.log)
        if job.status != JobStatus.SUCCEEDED:
            raise CommandError("training failed")
        self.stdout.write(self.style.SUCCESS(f"model {job.model_version} (activated={job.activated})"))
