import signal

from django.core.management.base import BaseCommand

from apps.forecasting.services.worker import ForecastWorker


class Command(BaseCommand):
    help = "Real-time forecast worker (new database readings, schedule, staff jobs, training)."

    def handle(self, *args, **options):
        worker = ForecastWorker()
        signal.signal(signal.SIGTERM, lambda *_: worker.stop.set())
        signal.signal(signal.SIGINT, lambda *_: worker.stop.set())
        worker.run_forever()
