from django.core.management.base import BaseCommand, CommandError

from apps.forecasting.models import ForecastRun, JobStatus
from apps.forecasting.services import forecast_service


class Command(BaseCommand):
    help = "Run one forecast now (synchronously) and print a summary."

    def add_arguments(self, parser):
        parser.add_argument("--model-version", default="")
        parser.add_argument("--history-days", type=int, default=None)

    def handle(self, *args, **opts):
        run = forecast_service.request_run(ForecastRun.Trigger.MANUAL, None, opts["model_version"], opts["history_days"])
        run = forecast_service.execute_run(run)
        if run.status != JobStatus.SUCCEEDED:
            raise CommandError(run.error)
        reasons = {}
        for e in run.eligibility:
            reasons[e.get("eligibility_reason")] = reasons.get(e.get("eligibility_reason"), 0) + 1
        self.stdout.write(self.style.SUCCESS(
            f"run {run.pk}: {run.points} points, origin {run.origin}, model {run.model_version}, "
            f"aliases {run.aliases}, eligibility {reasons}"))
