"""Draw at design resolution. All scene illustrations use contain scaling."""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageColor
import cv2

cv2.setNumThreads(1)


def font(size, bold=False):
    return ImageFont.truetype("DejaVuSerif" + ("-Bold" if bold else "") + ".ttf", size)


def lines(d, text, limit, size):
    while size >= 32:
        f = font(size)
        rows = [""]
        for word in text.split():
            trial = (rows[-1] + " " + word).strip()
            if d.textlength(trial, font=f) > limit:
                rows.append(word)
            else:
                rows[-1] = trial
        if len(rows) <= 3 and all(d.textlength(x, font=f) <= limit for x in rows):
            return rows, f
        size -= 2
    raise ValueError("Sayfa metni uzun, kısa caption ekleyin")


def star(d, x, y, r, color):
    d.polygon(
        [
            (
                x + math.cos(i * math.pi / 4) * (r if i % 2 == 0 else r * 0.28),
                y + math.sin(i * math.pi / 4) * (r if i % 2 == 0 else r * 0.28),
            )
            for i in range(8)
        ],
        fill=color,
    )


class Book:
    def __init__(self, c, title):
        self.c = c
        self.title = title
        self.scale = c["width"] / 1080
        self.size = (c["width"], c["height"])
        self.gold = c["gold"]
        self.ink = c["text_color"]
        self.paper = c["paper_color"]
        self.y = c["safe_top"]
        self.bottom = 1920 - c["safe_bottom"]
        back = Image.new("RGB", (1080, 1920), c["background"])
        shadow = Image.new("L", back.size)
        ImageDraw.Draw(shadow).rounded_rectangle((44, 106, 1060, 1880), 50, 150)
        back.paste(
            "#472517", (0, 0, 1080, 1920), shadow.filter(ImageFilter.GaussianBlur(28))
        )
        d = ImageDraw.Draw(back)
        d.rounded_rectangle((16, 52, 1056, 1868), 38, c["cloth"])
        for i in range(9):
            d.rounded_rectangle(
                (46, 85 - i * 3, 1043 - 3 * i, 1852 - i * 4),
                26,
                "#f3dfb9",
                outline="#b49066",
                width=2,
            )
        self.base = back
        y, x = np.ogrid[:1920, :1080]
        light = (
            1
            - 0.17 * np.exp(-(((x - 67) / 24) ** 2))
            - 0.06 * np.exp(-(((x - 95) / 48) ** 2))
            - 0.06 * (y / 1920) ** 2
            + 0.02 * np.sin(x / 125)
        )
        if c["paper_texture_enabled"]:
            light = light + np.random.default_rng(31).normal(0, 0.012, (1920, 1080))
        self.light = light.astype("float32")[:, :, None]

    def page(self, path, caption="", index=0, kind="page"):
        c = self.c
        cover = kind in ("cover", "back")
        im = self.base.copy()
        d = ImageDraw.Draw(im)
        d.rounded_rectangle(
            (24, 48, 1028, 1827), 32, c["cloth"] if cover else self.paper
        )

        def label(y, text, size, color=None, bold=False, x=540):
            d.text(
                (x, y), text, anchor="mm", font=font(size, bold), fill=color or self.ink
            )

        gold = self.gold
        if cover:
            for off in [0, 10]:
                d.rounded_rectangle(
                    (97 + off, 99 + off, 987 - off, 1775 - off),
                    38,
                    None,
                    gold,
                    4 if not off else 2,
                )
            for x in (123, 956):
                for y in (132, 1741):
                    star(d, x, y, 21, gold)
            label(self.y + 46, "M i n o M a s a l", 43, gold, True)
            rows, f = lines(d, self.title, 774, 94)
            for i, t in enumerate(rows):
                label(self.y + 152 + i * 103, t, f.size, self.paper)
            top = self.y + 210 + 103 * (len(rows) - 1)
            low = 1640
            if kind == "back":
                label(948, "Son", 130, self.paper, True)
                star(d, 540, 770, 45, gold)
                path = None
        else:
            top = self.y + 30
            low = self.bottom - 260 if caption else self.bottom + 40
            if kind == "end":
                caption = ""
                low = self.bottom - 204
                label(self.bottom - 113, "Son", 94, self.ink, True)
                label(self.bottom - 18, "M i n o M a s a l", 32, c["cloth"])
            if caption:
                right = 1080 - c["safe_right"]
                rows, f = lines(d, caption, right - 134, 54)
                for i, row in enumerate(rows):
                    label(
                        self.bottom - 100 + int((i - (len(rows) - 1) / 2) * 65),
                        row,
                        f.size,
                        x=(right + 126) // 2,
                    )
            label(134, "M İ N O M A S A L", 26, c["cloth"], True)
            for x in (337, 743):
                star(d, x, 134, 12, gold)
            label(1710, str(index).zfill(2), 36, c["cloth"])
            for x in (425, 655):
                d.line((x - 56, 1710, x + 56, 1710), gold, 3)
                star(d, x, 1710, 11, gold)
        # Embossed spine and gilt rule.
        for x, col in [(41, "#0f373a"), (58, gold), (64, "#795a3c")]:
            d.line((x, 85, x, 1790), col, 3)
        art = None
        if path:
            art = Image.open(path).convert("RGB")
            ratio = min((825 if cover else 903) / art.width, (low - top) / art.height)
            w, h = int(art.width * ratio), int(art.height * ratio)
            x, y = 545 - w // 2, (top + low - h) // 2
            d.rounded_rectangle(
                (x - 10, y - 10, x + w + 10, y + h + 10), 38, outline=gold, width=4
            )
            if cover:
                star(d, 540, 1690, 30, gold)
                for xx in [411, 669]:
                    star(d, xx, 1690, 13, gold)
        base = cv2.resize(
            np.clip(np.asarray(im) * self.light, 0, 255).astype("uint8"),
            self.size,
            interpolation=cv2.INTER_AREA,
        )
        if not art:
            return lambda u: base
        x, y, w, h = [round(v * self.scale) for v in (x, y, w, h)]
        a = cv2.resize(np.asarray(art), (w, h), interpolation=cv2.INTER_AREA)

        def frame(u):
            mode = c["motion"]
            if mode == "auto":
                mode = ["zoom_in", "zoom_out", "gentle_pan", "vertical_pan"][index % 4]
            z = c["zoom_amount"] if c["zoom_enabled"] else 0
            v = u * u * (3 - 2 * u)
            factor = 1 - z * (
                v if mode == "zoom_out" else 1 - v if mode == "zoom_in" else 0.5
            )
            dx, dy = (1 - factor) * w, (1 - factor) * h
            tx = dx * (v if mode == "gentle_pan" else 0.5)
            ty = dy * (v if mode == "vertical_pan" else 0.5)
            out = base.copy()
            cv2.warpAffine(
                a,
                np.float32([[factor, 0, tx], [0, factor, ty]]),
                (w, h),
                dst=out[y : y + h, x : x + w],
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_TRANSPARENT,
            )
            return out

        return frame
