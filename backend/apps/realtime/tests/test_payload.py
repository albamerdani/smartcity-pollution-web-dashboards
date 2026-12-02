from datetime import datetime, timezone as dt_tz

from django.test import SimpleTestCase

from apps.realtime.services import payload


class LiveEventTests(SimpleTestCase):
    def test_new_hour(self):
        a = datetime(2026, 1, 1, 10, 5, tzinfo=dt_tz.utc)
        self.assertTrue(payload.is_new_hour(None, a))
        self.assertFalse(payload.is_new_hour(a, a.replace(minute=55)))
        self.assertTrue(payload.is_new_hour(a, a.replace(hour=11, minute=0)))

    def test_live_event_keeps_reading_and_marks_source(self):
        ev = payload.as_live_event({"node": "elb_1", "values": {"pm25": 9.1}}, "database")
        self.assertEqual(ev["node"], "elb_1")
        self.assertEqual(ev["source"], "database")
        self.assertIn("received_at", ev)
