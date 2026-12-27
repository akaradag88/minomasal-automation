"""Offline calendar, manual launch and Meta upload checks."""

from datetime import datetime, timedelta
from unittest.mock import patch, Mock
from pathlib import Path
import os, tempfile
import reels
from calendar_book import calendar, START, END, DATA
from minomasal_asset_cache import save
from minomasal_book_layout import lines
from PIL import Image, ImageDraw
from hashlib import sha256


def check():
    rows = calendar()
    icons = DATA.with_name("motif.txt").read_text().splitlines()
    assert len(icons) == len(rows) == (END - START).days + 1 and all(
        len(x) == 6 for x in icons
    )
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for day, (role, title, pages) in rows.items():
        assert reels.metadata(str(day)) == (title, pages[-1])
        lines(d, title, 774, 94)
        for text in pages:
            lines(d, text, 804, 54)
        for h in [17, 18, 19, 21]:
            now = datetime.fromisoformat(str(day)).replace(hour=h)
            assert reels.select(now, "schedule") == (str(day) if h >= 18 else None)
            assert reels.select(now, "push") is None
    assert reels.select(datetime(2027, 3, 1, 18), "schedule") is None
    assert reels.select(datetime(2026, 12, 20, 21), "push") == reels.INTRO
    with tempfile.TemporaryDirectory() as td, patch.dict(
        os.environ, INSTAGRAM_ACCESS_TOKEN="mock", INSTAGRAM_USER_ID="1"
    ), patch.object(
        reels, "meta_request", side_effect=[{"id": "77"}, {"status_code": "FINISHED"}]
    ) as meta, patch.object(
        reels.requests, "post"
    ) as post, patch.object(
        reels.subprocess, "run"
    ):
        file = Path(td) / "instagram_book.mp4"
        file.write_bytes(b"test")
        file.with_name("reels.mp4").write_bytes(b"mock")
        save(
            file.with_name("render_report.json"),
            dict(
                title=reels.metadata(reels.INTRO)[0],
                status="rendered",
                black=0,
                freeze=0,
                width=1080,
                height=1920,
                av_delta=0.001,
                sha256=sha256(b"test").hexdigest(),
            ),
        )
        post.return_value.json.return_value = {"success": True}
        assert reels.upload(file, reels.INTRO) == "77"
        assert meta.call_args_list[0].kwargs["data"]["thumb_offset"] == 3000
        assert post.call_args.args[0].startswith("https://rupload.facebook.com/")
        post.return_value.ok = False
        post.return_value.json.return_value = {"debug_info": {"retriable": False}}
        meta.side_effect = [
            {"id": "78"},
            {"status_code": "IN_PROGRESS"},
            {"status_code": "IN_PROGRESS"},
            {"status_code": "FINISHED"},
        ]
        with patch.object(reels.time, "sleep"):
            assert reels.upload(file, reels.INTRO) == "78"
    print("70 days, 420 pages, date guards and mocked 3000ms upload PASS")


if __name__ == "__main__":
    check()
