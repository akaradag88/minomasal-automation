"""Safe local tests, no live credentials."""

import json, os, tempfile, unittest, wave
from unittest.mock import patch
from pathlib import Path
import numpy as np
from PIL import Image
import minomasal as classic
import minomasal_asset_cache as cache
import minomasal_instagram_book as book
from minomasal_book_layout import font
from minomasal_book_effects import geometry, turn
import minomasal_ledger as ledger


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.c = book.config(width=540, height=960)
        m = patch(
            "requests.sessions.Session.request", side_effect=AssertionError("network")
        )
        self.http = m.start()
        self.addCleanup(m.stop)
        m = patch.object(classic, "ROOT", self.root)
        m.start()
        self.addCleanup(m.stop)

    def test_config(self):
        for k, v in [
            ("page_turn_duration", 0),
            ("fps", 23),
            ("publish_enabled", True),
            ("allow_paid_api", True),
            ("page_turn_direction", "bad"),
        ]:
            with self.assertRaises(ValueError):
                book.config(**{k: v})

    def test_turkish(self):
        self.assertEqual(len({bytes(font(44).getmask(x)) for x in "ÇçĞğİıÖöŞşÜü"}), 12)

    def test_fold(self):
        u, x, scale, a, z = geometry(0.5, 0.75, False)
        self.assertTrue((np.diff(x) < 0).any() and (np.diff(x) > 0).any())
        self.assertGreater(z.max(), 0)
        self.assertGreater(np.ptp(x[:, -1]), 0.05)

    def test_directions(self):
        a = np.full((320, 180, 3), 160, np.uint8)
        b = np.full_like(a, 245)
        self.assertIs(turn(a, b, 0, self.c), a)
        self.assertIs(turn(a, b, 1, self.c), b)
        r = turn(a, b, 0.38, self.c)
        l = turn(a, b, 0.38, self.c, "page_turn_left_to_right")
        np.testing.assert_array_equal(l, r[:, ::-1])
        self.assertTrue(r.min() > 0 and np.ptp(r) > 30)

    def test_limit(self):
        for msg in ["4006", "daily quota", "RESOURCE_EXHAUSTED", "neuron quota"]:
            with self.assertRaises(cache.Quota):
                cache.check_limit(429, msg)
        self.assertTrue(cache.check_limit(429, "per minute"))

    def test_missing(self):
        cache.save(self.root / "hikaye.json", dict(scenes=[dict(narration="test")]))
        with self.assertRaisesRegex(FileNotFoundError, "01.jpg, ses_tam.wav"):
            book.render(self.root, self.root, self.c)
        self.http.assert_not_called()

    def test_cache(self):
        with patch.dict(
            os.environ,
            MINOMASAL_OFFLINE_MODE="false",
            MINOMASAL_ALLOW_GENERATION="true",
            MINOMASAL_ALLOW_PAID_API="",
        ), patch.object(
            classic, "gemini_text", return_value=('{"score":8}', None)
        ) as api:
            im = Image.new("RGB", (20, 20))
            classic.judge(im, [], [])
            classic.judge(im, [], [])
            self.assertEqual(api.call_count, 1)
            next((self.root / "objects/qc").iterdir()).write_bytes(b"bad")
            classic.judge(im, [], [])
            self.assertEqual(api.call_count, 2)

    def test_resume(self):
        f = self.root / "gorseller"
        f.mkdir()
        for i in range(1, 8):
            Image.new("RGB", (10, 10)).save(f / f"{i:02}.jpg")
        (f / "08.jpg").write_bytes(b"partial")
        story = dict(scenes=[dict(visual=str(i)) for i in range(10)])
        with patch.object(classic, "scene_prompt", return_value="prompt"), patch.object(
            classic, "cf_generate", side_effect=cache.Quota
        ) as api:
            with self.assertRaises(cache.Quota):
                classic.make_images(story, f)
            self.assertEqual(api.call_args.args[2], classic.SEED + 7)
        with patch.object(classic, "scene_prompt", return_value="prompt"), patch.object(
            classic, "cf_generate", return_value=Image.new("RGB", (90, 160))
        ) as api, patch.object(classic, "judge", return_value=(9, [])):
            self.assertEqual(len(classic.make_images(story, f)), 10)
            self.assertEqual(api.call_count, 3)

    def test_offline(self):
        with patch.dict(os.environ, MINOMASAL_OFFLINE_MODE="true"):
            with self.assertRaises(FileNotFoundError):
                classic.tts_scene("test")
            with self.assertRaises(FileNotFoundError):
                classic.cf_generate("x", [], 1, 128, 128)
        self.http.assert_not_called()

    def test_ledger(self):
        records = ledger.read(ledger.LEDGER)
        self.assertGreater(ledger.validate(records)["stories"], 0)
        next(iter(records["stories"].values()))["instagram_book_asset"] = {
            "url": "https://example.org/book"
        }
        ledger.validate(records)

    def test_audio(self):
        with patch.object(classic, "duration", return_value=20):
            path = self.root / "ses_kesim.json"
            cache.save(path, dict(cuts=[9, 5]))
            with self.assertRaises(ValueError):
                book.bounds(self.root, ["a", "b", "c"], None)
            cache.save(path, dict(cuts=[5, 11]))
            self.assertEqual(
                book.bounds(self.root, ["a", "b", "c"], None)[0], [0, 5, 11, 20]
            )

    def test_platform_routing(self):
        import hashlib, contextlib
        import minomasal_dual_publish as pub

        stage = self.root / "stage"
        stage.mkdir()
        classic_file = stage / "masal_short.mp4"
        classic_file.write_bytes(b"classic")
        with patch.dict(os.environ, MINOMASAL_INSTAGRAM_RENDER_MODE="classic"):
            self.assertEqual(pub.instagram_video(stage, {}), classic_file)
        video = stage / "instagram_book.mp4"
        video.write_bytes(b"book")
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        meta = dict(
            number=1,
            title="Test",
            topic=classic.KONULAR[0],
            instagram_mode="storybook",
            instagram_sha256=digest,
        )
        cache.save(stage / "metadata.json", meta)
        cache.save(
            stage / "render_report.json",
            dict(
                status="rendered",
                width=1080,
                height=1920,
                sha256=digest,
                freeze=0,
                black=0,
            ),
        )
        db = {"schema_version": 1, "stories": {}}
        file = self.root / "ledger.json"
        cache.save(file, db)

        def save_db(data, *args):
            cache.save(file, data)

        variables = dict(
            MINOMASAL_INSTAGRAM_RENDER_MODE="storybook",
            MINOMASAL_BOOK_APPROVED_SHA256=digest,
            MINOMASAL_OFFLINE_MODE="false",
            MINOMASAL_PUBLISH="true",
            PUBLISH_ENABLED="true",
            MINOMASAL_YOUTUBE_PRIVACY="public",
        )
        for k in (
            "YOUTUBE_CLIENT_ID",
            "YOUTUBE_CLIENT_SECRET",
            "YOUTUBE_REFRESH_TOKEN",
            "INSTAGRAM_ACCESS_TOKEN",
            "INSTAGRAM_USER_ID",
            "MINOMASAL_HOSTING_TOKEN",
        ):
            variables[k] = "mock"
        with contextlib.chdir(self.root), patch.dict(
            os.environ, variables
        ), patch.object(pub, "LEDGER", file), patch.object(
            pub, "save", side_effect=save_db
        ), patch.object(
            pub, "duration", return_value=68
        ), patch.object(
            pub, "upload_youtube", return_value="mock"
        ) as youtube, patch.object(
            pub,
            "graph",
            side_effect=[
                {"id": "container"},
                {"status_code": "FINISHED"},
                {"id": "post"},
            ],
        ) as graph, patch.object(
            pub.subprocess, "run"
        ) as gh, patch(
            "sys.argv", ["mock", "--stage", str(stage), "--number", "1"]
        ):
            gh.return_value.returncode = 1
            pub.main()
            pub.main()
            youtube.assert_called_once_with(classic_file, "Test", classic.KONULAR[0])
            self.assertEqual(graph.call_count, 3)
            record = ledger.read(file)["stories"]["1"]
            self.assertTrue(record["video_asset"]["url"].endswith("/minomasal-1.mp4"))
            self.assertEqual(
                record["instagram_book_asset"]["url"],
                graph.call_args_list[0].args[2]["video_url"],
            )
            self.assertTrue(
                record["instagram_book_asset"]["url"].endswith("/instagram-book-1.mp4")
            )
            video.write_bytes(b"corrupt")
            with self.assertRaises(RuntimeError):
                pub.instagram_video(stage, meta)

    def test_render_no_ledger_changes(self):
        checksum = ledger.LEDGER.read_bytes()
        cache.save(
            self.root / "hikaye.json",
            dict(title="Çiçek", scenes=[dict(narration="Öykü")]),
        )
        folder = self.root / "gorseller"
        folder.mkdir()
        Image.new("RGB", (500, 740), "teal").save(folder / "01.jpg")
        with wave.open(str(self.root / "ses_tam.wav"), "wb") as f:
            f.setparams((1, 2, 24000, 0, "NONE", ""))
            f.writeframes(bytes(48000 * 4))
        self.c.update(cover_duration=1, ending_duration=1, music_enabled=True)
        book.render(self.root, self.root, self.c)
        self.assertEqual(checksum, ledger.LEDGER.read_bytes())
        self.http.assert_not_called()
        self.assertEqual(ledger.read(self.root / "render_report.json")["frames"], 96)


if __name__ == "__main__":
    unittest.main()
