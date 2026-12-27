"""Visual prompts for February. One symbol per countable object."""

import math
from PIL import Image, ImageDraw

# Lowercase denotes a different colour. The last page retains the question's clues.
SHAPES = [
    ["", "C", "CT", "CTS", "CTS", "CTS"],
    ["C"] * 6,
    ["T"] * 6,
    ["S"] * 6,
    ["R"] * 6,
    ["O"] * 6,
    ["H"] * 6,
    ["S", "D", "D", "D", "D", "D"],
    ["Cc"] * 6,
    ["S", "S", "A", "A", "A", "A"],
    ["CS", "CS", "CSCS", "CSCSC", "CSCSC", "CSCSC"],
    ["TSt", "T", "TS", "TSt", "TSt", "TSt"],
    ["R", "R", "RC", "RCC", "RCC", "RCC"],
]
COUNTS = [
    [2, 1, 0, 0, 0, 0],
    [1] * 6,
    [1, 2, 2, 2, 2, 2],
    [0, 1, 2, 3, 3, 3],
    [0, 2, 4, 4, 4, 4],
    [0, 2, 5, 5, 5, 5],
    [0, 3, 6, 6, 6, 6],
    [4, 7, 4, 7, 7, 7],
    [0, 4, 8, 8, 8, 8],
    [0, 3, 6, 9, 9, 9],
    [5, 10, 5, 10, 10, 10],
    [0, 4, 4, 5, 5, 5],
    [0, 3, 5, 5, 5, 5],
    [3, 2, 1, 0, 0, 0],
    [0, 1, 3, 6, 6, 6],
]


def symbols(day, i):
    if day <= 13:
        return SHAPES[day - 1][i]
    n = COUNTS[day - 14][i]
    code = {
        15: "F",
        17: "W",
        18: "S",
        20: "cccCCC",
        21: "P",
        23: "c",
        24: "L",
        25: "S",
        26: "CCCTT",
        27: "F",
        28: "CTTSSS",
    }.get(day, "C")
    return (code * 10)[:n]


def card(day, i):
    im = Image.new("RGB", (900, 288), "#fff7dd")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((9, 9, 890, 278), 26, outline="#deb064", width=5)

    def shape(kind, x, y, r):
        c = {
            "C": "#2386c3",
            "T": "#f9af30",
            "S": "#e66353",
            "t": "#349769",
            "c": "#eb625d",
            "D": "#e66353",
        }.get(kind, "#18837b")
        if kind == "A":
            shape("S", x, y + 48, 62)
            shape("T", x, y - 44, 80)
        elif kind in "SROCcL":
            a = r * (1.72 if kind == "R" else 0.68 if kind == "O" else 1)
            f = d.rectangle if kind in "SR" else d.ellipse
            f(
                (x - a, y - r, x + a, y + r),
                fill=c if kind != "L" else None,
                outline=c,
                width=14,
            )
        elif kind == "P":
            d.ellipse((x - r * 0.75, y - r * 0.15, x + r * 0.75, y + r), fill="#814635")
            for k in (-0.68, 0, 0.68):
                d.ellipse(
                    (x + (k - 0.27) * r, y - r, x + (k + 0.27) * r, y - 0.35 * r),
                    fill="#814635",
                )
        elif kind == "W":
            d.ellipse((x - 0.71 * r, y - 0.4 * r, x + 0.71 * r, y + r), fill="#279bcc")
            d.polygon(
                [(x, y - r), (x - 0.66 * r, y), (x + 0.66 * r, y)], fill="#279bcc"
            )
        else:
            n = {"T": 3, "t": 3, "D": 4, "H": 6, "F": 10}[kind]
            points = []
            for j in range(n):
                a = 2 * math.pi * j / n
                radius = r * (0.49 if kind == "F" and j % 2 else 1)
                points.append((x + radius * math.sin(a), y - radius * math.cos(a)))
            d.polygon(points, fill="#ffac16" if kind == "F" else c)

    seq = symbols(day, i)
    if day == 13:
        shape("R", 450, 113, 78)
        for x in (368, 532)[: len(seq) - 1]:
            shape("C", x, 219, 35)
    elif not seq:
        d.rounded_rectangle((270, 75, 630, 213), 24, outline="#98784f", width=6)
    else:
        cols = {18: 2, 20: 3, 22: 4, 23: 3, 24: 5, 26: 3, 28: 3}.get(
            day, min(len(seq), 5)
        )
        rows = math.ceil(len(seq) / cols)
        for j, k in enumerate(seq):
            x = 450 + (j % cols - (cols - 1) / 2) * min(238, 800 / cols)
            y = 144 + (j // cols - (rows - 1) / 2) * 246 / rows
            radius = min(97, 316 / cols, 103 / rows)
            if day == 9:
                x = 303 + j * 294
                radius = 103 if j == 0 else 51
            if day == 8 and k == "S":
                radius = 69
            shape(k, x, y, radius)
    if day >= 14 and day != 26 and i in (3, 4):
        from PIL import ImageFont

        panel = im.resize((720, 230), Image.Resampling.LANCZOS)
        im = Image.new("RGB", (900, 288), "#fff7dd")
        im.paste(panel, (167, 29))
        ImageDraw.Draw(im).text(
            (88, 140),
            str(len(seq)),
            font=ImageFont.truetype("DejaVuSans-Bold.ttf", 103),
            fill="#164e51",
            anchor="mm",
        )
    return im


def illustrate(path, day, i):
    with Image.open(path) as src:
        art = src.convert("RGB")
    result = Image.new("RGB", (900, 1422))
    result.paste(art, (0, 288))
    result.paste(card(day, i), (0, 0))
    result.save(path, quality=96)
