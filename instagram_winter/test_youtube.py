import os
import unittest
from unittest.mock import patch
from pathlib import Path
import youtube


class YouTubeTest(unittest.TestCase):
    def test_unauthorized(self):
        with patch.dict(os.environ, YOUTUBE_PUBLISH="false"):
            with self.assertRaises(RuntimeError):
                youtube.upload(youtube.INTRO, Path("instagram_book.mp4"))

    def test_book(self):
        import tempfile, hashlib, json

        with tempfile.TemporaryDirectory() as d, patch.dict(
            os.environ,
            GITHUB_REF="refs/heads/main",
            YOUTUBE_PUBLISH="true",
            GITHUB_REPOSITORY="mock",
            GITHUB_SHA="mock",
            YOUTUBE_CLIENT_ID="mock",
            YOUTUBE_CLIENT_SECRET="mock",
            YOUTUBE_REFRESH_TOKEN="mock",
        ), patch("google.oauth2.credentials.Credentials"), patch(
            "googleapiclient.discovery.build"
        ) as build, patch.object(
            youtube.subprocess, "run"
        ) as run:
            f = Path(d) / "instagram_book.mp4"
            f.write_bytes(b"test")
            f.with_name("render_report.json").write_text(
                json.dumps(
                    dict(
                        title=youtube.metadata(youtube.INTRO)[0],
                        status="rendered",
                        sha256=hashlib.sha256(b"test").hexdigest(),
                        video_duration=68.708,
                    )
                )
            )
            insert = build.return_value.videos.return_value.insert
            insert.return_value.next_chunk.return_value = (
                None,
                {"id": "mock_test01", "status": {"privacyStatus": "public"}},
            )
            youtube.upload(youtube.INTRO, f)
            self.assertIn(
                "ref=refs/tags/minomasal-yt-winter-2026-12-20", run.call_args.args[0]
            )
            self.assertEqual(
                insert.call_args.kwargs["body"]["status"],
                {"privacyStatus": "public", "selfDeclaredMadeForKids": True},
            )
            self.assertIn(
                "Resimli Masal Kitabı",
                insert.call_args.kwargs["body"]["snippet"]["title"],
            )
            f.write_bytes(b"damaged")
            with self.assertRaises(RuntimeError):
                youtube.upload(youtube.INTRO, f)
            insert.assert_called_once()
