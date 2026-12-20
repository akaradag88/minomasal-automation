"""Daily Turkish storybooks. Run from the pinned storybook renderer directory."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import json, sys, wave, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from minomasal_asset_cache import save
from minomasal_instagram_book import config, render

START = date(2026, 12, 21)
END = date(2027, 2, 1)
DATA = Path(__file__).with_name("masallar.txt")
FLEET = {
    "Kepçe": ("Kuki", "#fdb332"),
    "İtfaiye": ("Lava", "#eb4939"),
    "Kurtarma": ("Atlas", "#ed8041"),
    "Polis": ("Poyraz", "#3366be"),
    "Vinç": ("Vini", "#ffbd42"),
    "Ambulans": ("Şifa", "#f9f8ec"),
    "Mikser": ("Miko", "#39aeac"),
}


def calendar():
    rows = {}
    for i, line in enumerate(DATA.read_text().splitlines()):
        role, title, *pages = line.split("|")
        if len(pages) != 6 or role not in FLEET or not all(pages):
            raise ValueError(title)
        rows[START + timedelta(days=i)] = (role, title, pages)
    if max(rows) != END or len(set(t for _, t, _ in rows.values())) != 43:
        raise ValueError("Takvim eksik")
    return rows


def draw(role, day, i, path):
    # The same cab, colour, wheels and equipment follow the vehicle across pages.
    _, color = FLEET[role]
    ink = "#283854"
    snow = "#fffaf1"
    sky = ["#92d6ed", "#a3d5ed", "#abdbec", "#ffd2a2", "#ffba92", "#898bc4"]
    im = Image.new("RGB", (1080, 1360), sky[i])
    d = ImageDraw.Draw(im)

    def oval(x, y, r, col):
        d.ellipse((x - r, y - r, x + r, y + r), col)

    def box(x, y, w, h, r, col):
        d.rounded_rectangle((x, y, x + w, y + h), r, col)

    def bar(a, b, width, c):
        d.line([a, b], c, width)

    rng = np.random.default_rng(day.toordinal())
    oval(180 + 140 * i, 235 - 25 * min(i, 5 - i), 92, "#fff5be")
    for x, y in [(65, 245), (520, 115), (900, 310)]:
        for k in range(4):
            oval(x + k * 56 - i * 9, y - 32 * (k % 3), 58, snow)
    for x in range(-160, 1400, 285):
        y = int(rng.integers(265, 530))
        d.polygon([(x - 340, 810), (x, y), (x + 340, 810)], "#739bb2")
        d.polygon(
            [
                (x - 90, y + 142),
                (x, y),
                (x + 90, y + 142),
                (x + 23, y + 103),
                (x, y + 135),
                (x - 35, y + 98),
            ],
            snow,
        )
    for x in range(-200, 1300, 180):
        x -= i * 25
        y = int(rng.integers(550, 700))
        house = rng.choice(["#c78061", "#e9b258", "#935856", "#6387a1"])
        box(x, y, 172, 300, 3, house)
        d.polygon([(x - 12, y), (x + 86, y - 90), (x + 184, y)], house)
        d.line([(x - 12, y), (x + 86, y - 90), (x + 184, y)], snow, 18)
        for j in (22, 96):
            box(x + j, y + 32, 48, 62, 6, "#ffe69d")
    for x in [35, 975, 1040]:
        for j in range(3):
            y = 450 + 90 * j
            d.polygon([(x, y), (x - 94, y + 183), (x + 94, y + 183)], "#29665e")
            d.polygon([(x, y), (x - 51, y + 98), (x + 51, y + 98)], snow)
    box(0, 790, 1080, 570, 0, "#ebf5fa")
    box(0, 908, 1080, 321, 0, "#7b8ba0")
    for x in range(-200, 1350, 260):
        box(x - 34 * i, 1175, 130, 18, 8, snow)
    for _ in range(98):
        oval(
            int(rng.integers(1080)),
            int(rng.integers(785)),
            int(rng.integers(2, 8)),
            snow,
        )
    d.ellipse((102, 1010, 960, 1120), "#425976")
    # Rear body and tools
    box(132, 837, 786, 147, 45, ink)
    box(136, 685, 475, 223, 45, color)
    if role in ("Ambulans", "Polis", "İtfaiye"):
        box(122, 560, 455, 365, 45, color)
        box(122, 752, 445, 45, 0, "#e74437" if role == "Ambulans" else snow)
        if role == "Ambulans":
            box(263, 596, 54, 143, 4, "#e74437")
            box(218, 640, 144, 54, 4, "#e74437")
        elif role == "Polis":
            d.regular_polygon((310, 680, 70), 5, rotation=180, fill="#ffc954")
            oval(310, 680, 32, snow)
        else:
            for y in [472, 545]:
                bar((84, y), (674, y), 22, ink)
            for x in range(109, 670, 62):
                bar((x, 472), (x, 545), 13, snow)
            oval(313, 703, 108, ink)
            oval(313, 703, 82, "#d07849")
            oval(313, 703, 47, ink)
    elif role == "Mikser":
        oval(338, 665, 221, ink)
        oval(338, 665, 209, snow)
        for k in range(0, 360, 90):
            d.pieslice((135, 462, 541, 868), k + i * 13, k + 46 + i * 13, color)
        oval(338, 665, 54, ink)
    else:
        tip = (109 + 12 * i, 365 + 36 * abs(3 - i))
        for w, c in [(94, ink), (67, color)]:
            d.line([(529, 795), (369, tip[1] + 15), tip], c, w, joint="curve")
        oval(369, tip[1] + 15, 38, ink)
        oval(369, tip[1] + 15, 21, "#fff1c8")
        bar(tip, (tip[0], tip[1] + 195), 14, ink)
        x, y = tip[0], tip[1] + 195
        if role == "Kepçe":
            d.polygon(
                [
                    (x - 65, y - 45),
                    (x + 33, y - 45),
                    (x + 46, y + 43),
                    (x + 131, y + 75),
                    (x - 41, y + 75),
                ],
                ink,
            )
        else:
            d.arc((x - 36, y - 35, x + 36, y + 40), -80, 202, ink, 15)
    box(495, 519, 407, 431, 73, ink)
    box(506, 530, 385, 404, 67, color)
    box(543, 565, 317, 209, 46, ink)
    box(554, 577, 295, 185, 38, "#d3f4f6")
    if role in ("Polis", "Ambulans", "İtfaiye", "Kurtarma"):
        box(595, 461, 203, 66, 19, ink)
        box(604, 470, 90, 47, 14, "#4785f2")
        box(699, 470, 90, 47, 14, "#ff564f")
    for x in [630, 761]:
        oval(x, 670, 47, snow)
        oval(x + 7, 673, 33, ink)
        oval(x + 16, 660, 11, snow)
    for x in [572, 826]:
        oval(x, 808, 21, "#ff9582")
    d.arc((641, 757, 757, 853), 12, 168, ink, 11)
    box(521, 870, 403, 58, 25, "#c3d1d6")
    for x in [253, 749]:
        for r, c in [(113, ink), (78, "#acbbcf"), (53, snow), (29, ink)]:
            oval(x, 989, r, c)
    # Picture cue follows each spoken sentence.
    icons = DATA.with_name("motif.txt").read_text().splitlines()[(day - START).days]
    x, y = 790, 242
    for a, b, r in [(x - 100, 431, 14), (x - 73, 388, 26), (x, y, 137)]:
        oval(a, b, r, ink)
        oval(a, b, r - 6, snow)
    face = ImageFont.truetype("NotoColorEmoji.ttf", 109)
    d.text((x, y), icons[i], font=face, anchor="mm", embedded_color=True)
    # Day-specific, page-specific composition without changing character proportions.
    factor = [0.85, 0.94, 0.88, 0.97, 0.9, 1][i]
    w, h = round(1080 * factor), round(1360 * factor)
    a, b = (1080 - w) // 2, (1360 - h) // 2
    im.crop((a, b, a + w, b + h)).resize((1080, 1360), Image.Resampling.LANCZOS).save(
        path, quality=96
    )


def prepare(day, folder):
    import sherpa_onnx as so

    role, title, pages = calendar()[day]
    model = Path("vits-piper-tr_TR-fettah-medium")
    vits = so.OfflineTtsVitsModelConfig(
        model=str(model / "tr_TR-fettah-medium.onnx"),
        tokens=str(model / "tokens.txt"),
        data_dir=str(model / "espeak-ng-data"),
    )
    tts = so.OfflineTts(
        so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=vits, num_threads=2))
    )
    images = folder / "gorseller"
    images.mkdir(parents=True, exist_ok=True)
    times = []
    with wave.open(str(folder / "ses_tam.wav"), "wb") as f:
        f.setparams((1, 2, 22050, 0, "NONE", ""))
        for i, t in enumerate(pages):
            draw(role, day, i, images / f"{i+1:02}.jpg")
            spoken = (title + ". " if i == 0 else "") + t
            voice = tts.generate(spoken, speed=0.88)
            audio = np.asarray(voice.samples)
            if (
                voice.sample_rate != 22050
                or len(audio) < 8000
                or not np.isfinite(audio).all()
                or abs(audio).max() < 0.01
            ):
                raise ValueError("Ses üretilemedi")
            f.writeframes(bytes(22050))
            f.writeframes((audio / abs(audio).max() * 24500).astype("<i2").tobytes())
            f.writeframes(bytes(88200 if i == 5 else 44100))
            times.append(f.tell() / 22050)
    save(folder / "ses_kesim.json", dict(cuts=times[:-1], source="Yerel Türkçe ses"))
    save(
        folder / "hikaye.json",
        dict(title=title, scenes=[dict(narration=t) for t in pages]),
    )


if __name__ == "__main__":
    day = date.fromisoformat(sys.argv[1])
    folder = Path("winter") / day.isoformat()
    prepare(day, folder)
    render(folder, folder / "output", config())
