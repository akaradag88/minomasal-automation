import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image, ImageChops, ImageStat
import calendar_book as book


class LocalArt(unittest.TestCase):
    def test_six_distinct_compositions(self):
        day = date(2026, 12, 26)
        with TemporaryDirectory() as root:
            thumbs = []
            for i in range(6):
                path = Path(root) / f"{i}.jpg"
                book.draw(book.calendar()[day][0], day, i, path)
                with Image.open(path) as art:
                    self.assertEqual(art.size, (1080, 1360))
                    thumb = art.resize((24, 32))
                for old in thumbs:
                    self.assertGreater(
                        max(ImageStat.Stat(ImageChops.difference(old, thumb)).mean), 15
                    )
                thumbs.append(thumb)

    def test_both_platforms_share_render(self):
        day = date(2026, 12, 26)
        with TemporaryDirectory() as root, patch("leda.verify"), patch(
            "leda.timing", return_value={"total": 32}
        ), patch("calendar_book.subprocess.run") as run:

            def render(cmd, check):
                self.assertEqual(cmd[0], "blender")
                self.assertEqual(cmd[-1], "5")
                self.assertTrue(check)
                for i in range(1, 7):
                    Image.new("RGB", (20, 26)).save(Path(cmd[-3]) / f"{i:02}.jpg")

            run.side_effect = render
            folder = Path(root)
            book.prepare(day, folder)
            book.prepare(day, folder)
            run.assert_called_once()
            (folder / "gorseller/03.jpg").unlink()
            book.prepare(day, folder)
            self.assertEqual(run.call_count, 2)
