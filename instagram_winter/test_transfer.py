from unittest import TestCase
from unittest.mock import patch, call
import reels


class Transfer(TestCase):
    def test_only_retry_processing_timeout(self):
        with patch.object(
            reels, "transfer", side_effect=[reels.ProcessingTimeout(), "42"]
        ) as send:
            self.assertEqual(reels.upload("file", "day"), "42")
            self.assertEqual(
                send.call_args_list,
                [call("file", "day", compact=False), call("file", "day", compact=True)],
            )
        with patch.object(reels, "transfer", side_effect=RuntimeError("auth")) as send:
            with self.assertRaises(RuntimeError):
                reels.upload("file", "day")
            send.assert_called_once()
