import unittest
from unittest.mock import patch
from datetime import datetime
import guard


class WatchTest(unittest.TestCase):
    def test_delayed_schedule(self):
        for value in ("2026-12-21T19:00", "2026-12-22T01:47", "2026-12-22T05:59"):
            self.assertEqual(guard.window(datetime.fromisoformat(value)), "2026-12-21")
        for value in ("2026-12-21T18:59", "2026-12-22T06:00", "2027-02-02T19:00"):
            self.assertIsNone(guard.window(datetime.fromisoformat(value)))
        self.assertEqual(
            guard.window(datetime(2026, 12, 22, 18, 37), True), "2026-12-22"
        )
        self.assertEqual(guard.window(datetime(2027, 2, 2, 1, 47)), "2027-02-01")

    def test_missing_start(self):
        with patch.object(
            guard, "api", side_effect=[[], {"workflow_runs": []}, {}]
        ) as api:
            guard.watch(datetime(2026, 12, 22, 19, 13))
            self.assertIn("inputs[preview]=false", api.call_args.args)

    def test_active(self):
        runs = [dict(status="in_progress", created_at="2026-12-22T15:37:00Z")]
        with patch.object(
            guard, "api", side_effect=[[], {"workflow_runs": runs}]
        ) as api:
            guard.watch(datetime(2026, 12, 22, 19, 13))
            self.assertEqual(api.call_count, 2)

    def test_partial(self):
        day = "2026-12-22"
        self.assertEqual(
            guard.inspect(day, {f"minomasal-sent-instagram-{day}"}), (["youtube"], [])
        )
        self.assertEqual(
            guard.inspect(
                day, {f"minomasal-yt-winter-{day}", f"minomasal-sent-instagram-{day}"}
            ),
            ([], ["youtube"]),
        )
        with patch.object(
            guard,
            "api",
            side_effect=[
                [
                    {"ref": f"refs/tags/minomasal-sent-{p}-{day}"}
                    for p in ("instagram", "youtube")
                ],
                {"workflow_runs": []},
            ],
        ) as api:
            guard.watch(datetime(2026, 12, 22, 20))
            self.assertEqual(api.call_count, 2)
