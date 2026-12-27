"""Daily Turkish storybooks. Run from the pinned storybook renderer directory."""

from datetime import date, timedelta
from pathlib import Path
import sys
import subprocess
import hashlib
import lesson
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from minomasal_asset_cache import save
from minomasal_instagram_book import config, render

from guard import FIRST as START, LAST as END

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
    if (
        max(rows) != END
        or len(set(t for _, t, _ in rows.values())) != (END - START).days + 1
    ):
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

    rng = np.random.default_rng(day.toordinal() * 6 + i)
    # Blend the horizon into a snow-lit sky; keep the subject on its own layer.
    horizon = np.array([255, 212, 157] if i > 2 else [255, 249, 230])
    top = np.array(im.getpixel((0, 0)))
    for y in range(800):
        d.line(
            (0, y, 1080, y),
            tuple(np.round(top + (horizon - top) * y / 800).astype(int)),
        )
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
    for x in range(-200, 1300, 180) if i in (0, 3, 4) else ():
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
    sentence = calendar()[day][2][i].lower()
    if i == 2 and "iki farklı yol" in sentence:
        # Overhead fork, with the vehicle approaching the decision point.
        box(0, 0, 1080, 1360, 0, "#d7edf0")
        for x in (-80, 1160):
            bar((540, 980), (x, -60), 390, "#8093aa")
            for j in range(9):
                a = 540 + (x - 540) * j / 9
                b = 980 - 1040 * j / 9
                bar((a, b), (a + (x - 540) / 18, b - 58), 16, snow)
        box(345, 890, 390, 470, 0, "#8093aa")
    elif i == 2:
        # High view of the work area, with a clear space for the story prop.
        for radius, shade in ((970, "#aac5d5"), (875, "#c8dde0"), (740, "#f1ece0")):
            oval(180, 335, radius, shade)
        for x, y in [(60, 772), (765, 295), (705, 540), (564, 731)]:
            d.polygon([(x, y - 122), (x - 46, y), (x + 46, y)], "#e57550")
            bar((x - 24, y - 45), (x + 24, y - 45), 14, snow)
            box(x - 54, y, 108, 17, 7, ink)
    elif i in (0, 3, 4):
        d.polygon([(0, 900), (1080, 800), (1080, 1170), (0, 1340)], "#7b8ba0")
        for x in range(-200, 1350, 260):
            bar((x, 1230 - x * 0.15), (x + 118, 1212 - x * 0.15), 18, snow)
    else:
        for x, y in [(20, 1240), (280, 1000), (920, 1220)]:
            for j in range(3):
                yy = y - 220 * j
                d.polygon([(x, yy - 470), (x - 263, yy), (x + 263, yy)], "#286965")
                d.polygon(
                    [(x, yy - 475), (x - 185, yy - 150), (x + 185, yy - 150)], snow
                )
    for _ in range(98):
        oval(
            int(rng.integers(1080)),
            int(rng.integers(785)),
            int(rng.integers(2, 8)),
            snow,
        )
    backdrop = im
    im = Image.new("RGBA", backdrop.size)
    d = ImageDraw.Draw(im)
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
        oval(x + [15, -10, 0, 17, 8, 0][i], [665, 682, 651, 677, 659, 671][i], 33, ink)
        oval(x + 16, 660, 11, snow)
    for x in [572, 826]:
        oval(x, 808, 21, "#ff9582")
    if i == 2 or any(
        word in sentence for word in ("takıl", "kırıl", "kork", "kaybol", "durdu")
    ):
        d.arc((641, 806, 757, 884), 198, 342, ink, 11)
    elif i == 1:
        oval(699, 818, 22, ink)
    else:
        d.arc((641, 757, 757, 853), 12, 168, ink, 11)
    box(521, 870, 403, 58, 25, "#c3d1d6")
    for x in [253, 749]:
        for r, c in [(113, ink), (78, "#acbbcf"), (53, snow), (29, ink)]:
            oval(x, 989, r, c)
    # Use the story's prop as foreground, detail, or destination.
    icons = DATA.with_name("motif.txt").read_text().splitlines()[(day - START).days]
    prop = Image.new("RGBA", (164, 164))
    face = ImageFont.truetype("NotoColorEmoji.ttf", 109)
    ImageDraw.Draw(prop).text(
        (82, 82), icons[i], font=face, anchor="mm", embedded_color=True
    )
    x, y, size = [
        (832, 790, 246),
        (486, 533, 640),
        (228, 287, 300),
        (244, 969, 381),
        (521, 512, 338),
        (866, 321, 230),
    ][i]
    prop = prop.resize((size, size), Image.Resampling.LANCZOS)

    def place():
        backdrop.paste(prop, (x - size // 2, y - size // 2), prop)

    if i in (2, 4, 5):
        place()
    scale, left, top = [
        (0.72, -38, 409),
        (0.51, 574, 650),
        (0.58, 230, 571),
        (1.07, 203, 1),
        (0.82, 123, 344),
        (1.95, -827, -601),
    ][i]
    if i in (1, 3):
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    hero = im.resize(
        (round(1080 * scale), round(1360 * scale)), Image.Resampling.LANCZOS
    )
    backdrop.paste(hero, (left, top), hero)
    if i in (0, 1, 3):
        place()
    backdrop.save(path, quality=96)


def prepare(day, folder):
    import leda

    _, title, pages = calendar()[day]
    wav = folder / "ses_tam.wav"
    leda.verify(wav, [title + ".", *pages])
    timing = leda.timing(wav, [title + ". " + pages[0], *pages[1:]])
    images = folder / "gorseller"
    images.mkdir(parents=True, exist_ok=True)
    role = calendar()[day][0]
    if day >= date(2026, 12, 25):
        script = Path(__file__).with_name("local3d.py").resolve()
        digest = hashlib.sha256(
            script.read_bytes()
            + Path(lesson.__file__).read_bytes()
            + str((day, role, title, pages)).encode()
        ).hexdigest()
        marker = images / "scene.sha256"
        if (
            not marker.exists()
            or marker.read_text() != digest
            or not all((images / f"{i:02}.jpg").exists() for i in range(1, 7))
        ):
            subprocess.run(
                [
                    "blender",
                    "-b",
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(script),
                    "--",
                    str(images.resolve()),
                    "900",
                    str((day - START).days),
                ],
                check=True,
            )
            for i in range(1, 7):
                with Image.open(images / f"{i:02}.jpg") as frame:
                    frame.verify()
                if day.month == 2:
                    lesson.illustrate(images / f"{i:02}.jpg", day.day, i - 1)
            marker.write_text(digest)
    else:
        for i in range(len(pages)):
            draw(role, day, i, images / f"{i+1:02}.jpg")
    story = dict(title=title, scenes=[dict(narration=t) for t in pages])
    save(folder / "ses_kesim.json", timing)
    save(folder / "hikaye.json", story)
    print(f"::notice::Leda {day} • {timing['total']:.2f} saniye • {len(pages)} sayfa")
    return story, timing


def classic_video(folder, story, timing):
    import minomasal as engine
    from PIL import ImageOps, ImageFilter

    images = []
    audios = []
    output = (folder / "youtube").resolve()
    output.mkdir(exist_ok=True)
    boundaries = [0, *timing["cuts"], timing["total"]]
    for i, (start, end) in enumerate(zip(boundaries, boundaries[1:]), 1):
        # Leave room for the classic renderer's six percent camera zoom.
        with Image.open(folder / "gorseller" / f"{i:02}.jpg") as src:
            canvas = ImageOps.fit(src, (1080, 1920)).filter(
                ImageFilter.GaussianBlur(30)
            )
            art = ImageOps.contain(src, (995, 1520))
            canvas.paste(art, ((1080 - art.width) // 2, 220))
            image = output / f"{i:02}.jpg"
            canvas.save(image, quality=96)
        audio = output / f"{i:02}.wav"
        engine.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                folder / "ses_tam.wav",
                "-ss",
                start,
                "-to",
                end,
                audio,
            ]
        )
        images.append(image)
        audios.append((audio, end - start, []))
    video = engine.render(story, images, audios, output)
    if abs(engine.duration(video) - timing["total"]) > 0.65:
        raise RuntimeError("YouTube süre farkı")
    return video


if __name__ == "__main__":
    day = date.fromisoformat(sys.argv[1])
    folder = Path("winter") / day.isoformat()
    story, timing = prepare(day, folder)
    if sys.argv[2] == "youtube":
        classic_video(folder, story, timing)
    elif sys.argv[2] == "instagram":
        render(folder, folder / "output", config())
    else:
        raise ValueError("Platform eksik")
