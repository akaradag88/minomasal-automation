import unittest
from unittest.mock import patch
from datetime import datetime
import guard


class WatchTest(unittest.TestCase):
    def test_delayed_schedule(self):
        for value in ("2026-12-21T19:00", "2026-12-21T23:59"):
            self.assertEqual(guard.window(datetime.fromisoformat(value)), "2026-12-21")
        for value in (
            "2026-12-21T17:59",
            "2026-12-22T00:00",
            "2026-12-22T05:59",
            "2027-03-01T18:00",
        ):
            self.assertIsNone(guard.window(datetime.fromisoformat(value)))
        self.assertEqual(
            guard.window(datetime(2026, 12, 22, 18, 37), True), "2026-12-22"
        )
        self.assertIsNone(guard.window(datetime(2027, 2, 2, 1, 47)))
        self.assertIsNone(guard.window(datetime(2026, 12, 25, 12, 29), True))
        self.assertEqual(
            guard.window(datetime(2026, 12, 25, 12, 30), True), "2026-12-25"
        )

    def test_wait_for_evening(self):
        with patch.object(guard, "datetime", wraps=datetime) as clock, patch.object(
            guard.time, "sleep"
        ) as sleep:
            clock.now.side_effect = [
                datetime(2026, 12, 25, h, tzinfo=guard.TZ) for h in [14, 18]
            ]
            guard.gate("2026-12-25")
            sleep.assert_called_once_with(14400)
        with patch.object(guard, "api") as api:
            guard.watch(datetime(2026, 12, 26, 2))
            api.assert_not_called()

    def test_early_arm(self):
        with patch.object(guard, "datetime", wraps=datetime) as clock, patch.object(
            guard.time, "sleep"
        ) as sleep:
            clock.now.return_value = datetime(2026, 12, 29, 8, 47, tzinfo=guard.TZ)
            guard.arm()
            sleep.assert_called_once_with(328 * 60)

    def test_rescue(self):
        start = datetime(2027, 2, 28, 14, 15, tzinfo=guard.TZ)
        with patch.object(guard, "datetime", wraps=datetime) as clock, patch.object(
            guard.time, "sleep"
        ) as sleep, patch.object(guard, "watch") as check:
            clock.now.return_value = start

            def advance(seconds):
                from datetime import timedelta

                clock.now.return_value += timedelta(seconds=seconds)

            sleep.side_effect = advance
            guard.rescue()
            self.assertEqual(
                [r.args[0].strftime("%H:%M") for r in check.call_args_list],
                ["14:15", "17:35", "18:15", "19:30"],
            )
            clock.now.return_value = start.replace(hour=23)
            guard.rescue()
            self.assertEqual(check.call_count, 5)
            self.assertEqual(sleep.call_count, 3)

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

    def test_delayed_recovery_single_platform(self):
        now = datetime(2026, 12, 28, 23, 18, tzinfo=guard.TZ)
        tags = [{"ref": "refs/tags/minomasal-sent-youtube-2026-12-28"}]
        with patch.object(guard, "datetime", wraps=datetime) as clock, patch.object(
            guard, "api", side_effect=[tags, {"workflow_runs": []}, {}]
        ) as api, patch.object(guard.time, "sleep") as wait:
            clock.now.return_value = now
            guard.rescue()
            wait.assert_not_called()
            self.assertIn("inputs[preview]=false", api.call_args.args)

    def test_no_dispatch_when_both_reserved(self):
        tags = [
            {"ref": f"refs/tags/minomasal-{prefix}winter-2026-12-28"}
            for prefix in ("yt-", "")
        ]
        with patch.object(
            guard, "api", side_effect=[tags, {"workflow_runs": []}]
        ) as api:
            with self.assertRaises(RuntimeError):
                guard.watch(datetime(2026, 12, 28, 19, 30))
            self.assertEqual(api.call_count, 2)

    def test_seed_once_and_stop_at_calendar_end(self):
        with patch.object(
            guard,
            "api",
            side_effect=[
                {"workflow_runs": []},
                {},
                {
                    "workflow_runs": [
                        dict(display_title="Winter timer 2027-01-01", status="waiting")
                    ]
                },
            ],
        ) as api:
            guard.seed(datetime(2026, 12, 31, 19, 29))
            guard.seed(datetime(2027, 2, 28, 19, 30))
            api.assert_not_called()
            guard.seed(datetime(2026, 12, 31, 19, 30))
            self.assertIn("inputs[day]=2027-01-01", api.call_args.args)
            guard.seed(datetime(2026, 12, 31, 22, 30))
            self.assertEqual(api.call_count, 3)

    def test_timer_date(self):
        with patch.object(guard, "rescue") as rescue:
            with self.assertRaises(RuntimeError):
                guard.timer(datetime(2027, 1, 2, 15, 30), "2027-01-01")
            guard.timer(datetime(2027, 1, 1, 15, 30), "2027-01-01")
            rescue.assert_called_once()
