import base64, io, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from PIL import Image
import scenes
from calendar_book import calendar


def picture(i):
    b = io.BytesIO()
    Image.new("RGB", (504, 896), (i * 40, 100, 190)).save(b, "PNG")
    return b.getvalue()


class Scenes(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)
        (self.folder / "gorseller").mkdir()
        self.row = next(iter(calendar().values()))

    def test_story(self):
        prompts = set()
        for row in calendar().values():
            for i, page in enumerate(row[2]):
                desc = scenes.prompt(row, i)
                self.assertIn(f"beat {i+1}: {page}", desc)
                self.assertIn("Vertical 9:16", desc)
                self.assertIn("soft 3D", desc)
                self.assertIn(scenes.DETAILS[row[0]], desc)
                prompts.add(desc)
        self.assertEqual(len(prompts), 258)

    @patch.dict(os.environ, GEMINI_IMAGE_API_KEY=" dummy ")
    @patch("scenes.requests.post")
    def test_resume(self, post):
        def ok(i):
            r = Mock(status_code=200)
            r.json.return_value = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": "image/png",
                                        "data": base64.b64encode(picture(i)).decode(),
                                    }
                                }
                            ]
                        }
                    }
                ]
            }
            return r

        post.side_effect = [
            ok(0),
            Mock(status_code=429, text="free_tier limit: 0 dummy"),
        ] + [ok(i) for i in range(1, 6)]
        with self.assertRaisesRegex(RuntimeError, "429 ücretsiz kota sıfır$"):
            scenes.frames(self.row, self.folder, True)
        with self.assertRaises(RuntimeError):
            scenes.frames(self.row, self.folder)
        scenes.frames(self.row, self.folder, True)
        for _ in range(2):
            scenes.frames(self.row, self.folder)
        self.assertEqual(post.call_count, 7)
        for call in post.call_args_list[1:]:
            self.assertEqual(call.kwargs["headers"]["x-goog-api-key"], "dummy")
            self.assertEqual(
                base64.b64decode(
                    call.kwargs["json"]["contents"][0]["parts"][1]["inlineData"]["data"]
                ),
                (self.folder / "gorseller/01.jpg").read_bytes(),
            )
        self.assertEqual(len(list((self.folder / "gorseller").glob("*.jpg"))), 6)

    @patch.dict(os.environ, GEMINI_IMAGE_API_KEY="dummy")
    @patch("scenes.generate", return_value=picture(0))
    def test_duplicate(self, gen):
        with self.assertRaisesRegex(ValueError, "Benzer"):
            scenes.frames(self.row, self.folder, True)
