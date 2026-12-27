"""Blender CPU storybook stage. Run with blender -b -P local3d.py -- folder width."""

import bmesh
import bpy as b, sys, random, math
from mathutils import Vector
from math import pi, cos, sin
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1 :]
out = Path(args[0]).resolve()
out.mkdir(exist_ok=True, parents=True)
w = int(args[1])
gold = "ffac18"
dark = "233052"
cream = "fff4dc"
red = "de4145"
snow = "f5faff"
wood = "904d41"


def rgb(c):
    return [(int(c[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)]


def material(c):
    if c in mats:
        return mats[c]
    m = b.data.materials.new(c)
    m.use_nodes = True
    node = m.node_tree.nodes.get("Principled BSDF")
    col = rgb(c) + [1]
    node.inputs["Base Color"].default_value = col
    node.inputs["Roughness"].default_value = 0.37
    if c in ("ffb615", "ffb959", "fffaaa"):
        node.inputs[
            "Emission Color" if b.app.version >= (4, 0, 0) else "Emission"
        ].default_value = col
        node.inputs["Emission Strength"].default_value = 2 if night else 0.12
    mats[c] = m
    return m


def finish(p, d, c, r=0, kind="cube", radius=0.2):
    mesh = b.data.meshes.new(kind)
    bm = bmesh.new()
    if kind == "cube":
        bmesh.ops.create_cube(bm, size=2)
    elif kind == "ball":
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1)
    else:
        bmesh.ops.create_cone(
            bm, cap_ends=True, segments=24, radius1=radius, radius2=0.028, depth=0.5
        )
    bm.to_mesh(mesh)
    bm.free()
    o = b.data.objects.new(kind, mesh)
    b.context.collection.objects.link(o)
    o.location = p
    for v in o.data.vertices:
        v.co.x *= d[0] / 2
        v.co.y *= d[1] / 2
        v.co.z *= d[2] / 2
    o.data.materials.append(material(c))
    if r:
        mod = o.modifiers.new("soft", "BEVEL")
        mod.width = r
        mod.segments = 5
        mod.harden_normals = True
        o.modifiers.new("normals", "WEIGHTED_NORMAL")
    for f in o.data.polygons:
        f.use_smooth = True
    return o


def box(p, d, c, r=0.06):
    return finish(p, d, c, r)


def ball(p, d, c):
    return finish(p, d, c, kind="ball")


def beam(a, z, t, c):
    v = Vector(z) - Vector(a)
    obj = box(Vector(a) + v / 2, (t, t, v.length + t * 0.3), c, t * 0.24)
    obj.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    return obj


def star(x, y, z, r, angle):
    pts = [
        (
            x + r * (1 if j % 2 == 0 else 0.52) * sin(j * pi / 5 + angle),
            y + dy,
            z + r * (1 if j % 2 == 0 else 0.52) * cos(j * pi / 5 + angle),
        )
        for dy in (-0.13, 0.13)
        for j in range(10)
    ]
    mesh = b.data.meshes.new("star")
    mesh.from_pydata(
        pts,
        [],
        [tuple(reversed(range(10))), tuple(range(10, 20))]
        + [(j, (j + 1) % 10, (j + 1) % 10 + 10, j + 10) for j in range(10)],
    )
    o = b.data.objects.new("star", mesh)
    b.context.collection.objects.link(o)
    mesh.materials.append(material("ffb615"))
    mod = o.modifiers.new("round", "BEVEL")
    mod.width = 0.065
    mod.segments = 5
    for j in range(5):
        a = j * 2 * pi / 5 + angle
        ball(
            (x + 0.61 * r * sin(a), y - 0.14, z + 0.61 * r * cos(a)),
            (0.09, 0.06, 0.09),
            "fffaaa",
        )


def house(x, y, s, c):
    for j in range(15):
        box(
            (x, y, (2.92 + 0.09 * j) * s),
            ((4 - 0.255 * j) * s, 2.97 * s, 0.15 * s),
            c,
            0.025,
        )
    box((x, y, 1.45 * s), (4 * s, 3 * s, 2.9 * s), c)
    for k in (-1, 1):
        for dz, col in [(0, wood), (0.18, snow)]:
            box(
                (x + k * 1.17 * s, y, (3.62 + dz) * s),
                (3 * s, 3.6 * s, 0.27 * s),
                col,
                0.11 * s,
            ).rotation_euler.y = (
                k * 0.58
            )
        for j in range(2):
            xx = x + k * 1.28 * s
            yy = y - 1.55 * s
            zz = (0.9 + j * 1.27) * s
            box((xx, yy, zz), (0.91 * s, 0.22 * s, 1.06 * s), cream)
            box((xx, yy - 0.09 * s, zz), (0.75 * s, 0.12 * s, 0.91 * s), "ffb959")
            box((xx, yy - 0.16 * s, zz), (0.06 * s, 0.07 * s, 0.91 * s), wood)
            box((xx, yy - 0.16 * s, zz), (0.75 * s, 0.07 * s, 0.06 * s), wood)
    box((x, y - 1.57 * s, s), (1.08 * s, 0.23 * s, 2.1 * s), "247882", 0.15 * s)
    ball((x + 0.34 * s, y - 1.72 * s, s), (0.15 * s,) * 3, gold)
    for j in range(-6, 7):
        ball(
            (x + j * 0.34 * s, y - 1.84 * s, (4.23 - abs(j) * 0.22) * s),
            (0.13 * s,) * 3,
            "fffaaa",
        )


def pine(x, y, h):
    for j in range(3):
        for dz, col in [(0, "247571"), (0.104, snow)]:
            finish(
                (x, y, h * (0.29 + 0.2 * j + dz)),
                (2 * h,) * 3,
                col,
                h * 0.035,
                "pine",
                0.29 - j * 0.05,
            )


def equipment(x, i):
    if role in ("Ambulans", "Polis", "İtfaiye", "Kurtarma"):
        box((x, -0.72, 3.09), (1.48, 0.42, 0.17), dark)
        for k in (-1, 1):
            box(
                (x + k * 0.42, -0.72, 3.24),
                (0.72, 0.39, 0.27),
                red if k == 1 else "2587ec",
                0.12,
            )
        if role == "Ambulans":
            box((x, 1.48, 2.21), (2.21, 2.55, 2.44), cream, 0.25)
            for k in (-1, 1):
                xx = x + 1.11 * k
                box((xx, 1.5, 1.65), (0.05, 2.3, 0.22), red)
                box((xx, 1.54, 2.56), (0.08, 1.97, 1.29), "497698", 0.04)
                box((xx + k * 0.05, 1.09, 2.52), (0.06, 0.19, 0.72), snow)
                box((xx + k * 0.05, 1.09, 2.52), (0.08, 0.72, 0.19), snow)
                # Child's face and tucked blanket behind the side window
                ball((xx + k * 0.08, 1.98, 2.62), (0.26, 0.66, 0.67), "713f34")
                ball((xx + k * 0.14, 1.98, 2.54), (0.3, 0.59, 0.57), "ffbd88")
                for u in (-0.12, 0.12):
                    ball(
                        (xx + k * 0.29, 1.98 + u, 2.56),
                        (0.037, 0.093, 0.028 if i else 0.09),
                        dark,
                    )
                ball((xx + k * 0.22, 1.98, 2.23), (0.29, 0.86, 0.35), "67cdc7")
        elif role == "İtfaiye":
            box((x, 1.55, 1.92), (2.1, 2.4, 1.5), red, 0.18)
            for k in (-1, 1):
                beam(
                    (x + k * 0.43, 2.5, 2.86),
                    (x + k * 0.43, -0.18, 3 + i * 0.18),
                    0.13,
                    cream,
                )
            for j in range(8):
                y = 2.5 - j * 0.36
                z = 2.86 + j * 0.36 / 2.68 * (0.14 + i * 0.18)
                beam((x - 0.43, y, z), (x + 0.43, y, z), 0.09, cream)
        else:
            box((x, 1.36, 1.68), (2.1, 2.5, 1.16), gold, 0.24)
            for k in (-1, 1):
                box((x + k * 1.06, 1.4, 1.76), (0.07, 2.2, 0.25), cream)
            if role == "Kurtarma":
                beam((x, 2, 2), (x, 3.6, 3.4), 0.34, dark)
                beam((x, 3.6, 3.4), (x, 3.6, 2.3), 0.05, wood)
    elif role == "Mikser":
        ball((x, 1.64, 2.35), (2.14, 2.7, 2.23), cream)
        ball((x, 1.64, 2.35), (2.22, 0.96, 2.31), gold)
        beam((x, 2.65, 2.22), (x + 1.7, 2, 1.07), 0.32, dark)
    else:
        tip = (1.45, 0, 3.45 + sin(i))
        beam((x, 1.6, 1.9), (x + 0.8, 1.4, 3.68), 0.48, gold)
        beam((x + 0.8, 1.4, 3.68), tip, 0.38, gold)
        beam(tip, (1.45, 0, 1.75 + sin(i)), 0.23 if role == "Kepçe" else 0.05, dark)
        if role == "Kepçe":
            box((1.45, 0, 1.56 + sin(i)), (1.17, 0.85, 0.62), gold, 0.18)
        else:
            ball((1.45, 0, 1.75 + sin(i)), (0.3, 0.32, 0.36), dark)
            box((1.45, 0, 1.21 + sin(i)), (1.2, 0.76, 0.76), wood, 0.1)


def scenery(i):
    # Stage the story's object in the foreground as the action develops.
    x, y = 1.35, -1.75

    def about(*words):
        return any(w in title for w in words)

    if about("Tohum", "Bahçe", "Yarım Ay", "Ağacı"):
        box((x, y, 0.35), (1.53, 1.05, 0.67), wood, 0.13)
        for j in range(1 + min(i, 3)):
            u = x - 0.58 + 0.38 * j
            beam((u, y, 0.67), (u, y, 0.94 + i * 0.18), 0.08, "48964e")
            ball((u + 0.13, y, 0.91 + i * 0.18), (0.44, 0.14, 0.2), "7bcc49")
            if i >= 4:
                ball((u, y, 1.05 + i * 0.18), (0.27,) * 3, red)
    elif about("Köprü", "Dere", "Havuzu", "Damlası"):
        ball((2.7, 0, 0), (3.9, 6.5, 0.18), "62cced")
        if about("Köprü"):
            for j in range(7):
                if i < 4 and j == 3:
                    continue
                box((0.86 + j * 0.53, y, 0.34), (0.51, 1.5, 0.26), wood)
    elif about("Saat", "Kulesi", "Fener", "Gece", "Durağı", "Sisli"):
        box((x, y, 1.6), (0.18, 0.18, 3.2), dark)
        if about("Saat"):
            ball((x, y, 3), (1.7, 0.28, 1.7), cream)
            for a in (1, i * 1.35):
                beam(
                    (x, y - 0.17, 3),
                    (x + 0.57 * sin(a), y - 0.17, 3 + 0.57 * cos(a)),
                    0.084,
                    dark,
                )
        else:
            box(
                (x, y, 3.17), (0.69, 0.68, 0.92), "fffaaa" if i >= 3 else "537491", 0.17
            )
            box((x, y, 3.66), (0.82, 0.8, 0.16), dark)
    elif about("Balon", "Köpük", "Taşlar", "Konvoy"):
        for j, c in enumerate(["ad7de6", "f36e53", "f7d542", "52badd"]):
            xx = x + 0.54 * (j % 2)
            z = (
                0.29 + j * 0.34
                if about("Taşlar", "Konvoy")
                else 1 + j * 0.55 + i * 0.24
            )
            ball((xx, y + j * 0.32, z), (0.69, 0.65, 0.71), c)
            if about("Balon"):
                beam((xx, y + j * 0.32, z), (x, y, 0.23), 0.025, wood)
    elif about("Satranç", "Sahnesi", "Kapısı", "Tüneli", "Parkı"):
        for j in range(5):
            for k in range(5):
                box(
                    (0.9 + 0.55 * j, -2 + 0.55 * k, 0.1),
                    (0.54, 0.54, 0.2),
                    cream if (j + k) % 2 else dark,
                )
        if about("Kapısı", "Tüneli"):
            for dx in (0.78, 3.29):
                box((dx, 0, 1.5), (0.32, 0.55, 3), wood)
            box((2, 0, 3), (3, 0.6, 0.4), wood)
    elif about(
        "Çantası",
        "Battaniyesi",
        "Ayısı",
        "Halatı",
        "Teker",
        "Yolu",
        "Harita",
        "Oku",
        "Sesi",
    ):
        if index == 5:
            return
        box(
            (x, y, 0.52),
            (1.35, 0.9, 1.03),
            red if role == "Ambulans" else "27a59b",
            0.19,
        )
        box((x, y, 1.12), (0.63, 0.17, 0.21), dark)
        box((x, y - 0.46, 0.54), (0.19, 0.07, 0.66), cream)
        box((x, y - 0.46, 0.54), (0.65, 0.09, 0.19), cream)
    elif about("Serçe"):
        bird()


def road(i):
    fork = i == 2 and "iki farklı yol" in pages[i]
    box((-1.4, 0.5 if fork else -3, -0.012), (3.92, 5 if fork else 12, 0.035), "657999")
    if fork:
        for k in (-1, 1):
            obj = box(
                (-1.4 + k * 2.65, -4, 0.023 + k * 0.003), (3.4, 7, 0.04), "657999"
            )
            obj.rotation_euler.z = k * 0.89
    if "Geçit" in title or "Tatbikat" in title:
        for j in range(6):
            box((-3 + j * 0.64, -3, 0.03), (0.38, 2, 0.05), cream)
        box((0.9, -2, 1.96), (0.14, 0.14, 4), dark)
        ball((0.9, -2, 4), (0.78, 0.78, 0.78), dark if i < 3 else "fffaaa")
    if "Rampa" in title:
        for j in range(3):
            box(
                (1.9, 1.9 + j * 0.52, 0.125 * (j + 1)),
                (2, 0.55, 0.25 * (j + 1)),
                "b99b87",
            )
        if i >= 3:
            box((1.85, 1, 0.45), (1.8, 4.5, 0.15), "8596a8").rotation_euler.x = 0.19


def vehicle(i):
    x = -1.4
    box((x, 0.6, 0.71), (2.1, 4.4, 0.62), dark, 0.21)
    box((x, 0.6, 1.05), (2.25, 4.47, 0.44), gold, 0.16)
    for k in (-1, 1):
        for y in (-0.9, 1, 2.13):
            for dx, r, c in [
                (1, 0.99, "202543"),
                (1.19, 0.66, "7186a0"),
                (1.26, 0.46, cream),
                (1.3, 0.24, gold),
            ]:
                ball((x + k * dx, y, 0.49), (0.43 if dx == 1 else 0.15, r, r), c)
        box((x + k * 0.8, 1.6, 1.48), (0.55, 2, 0.68), gold, 0.14)
        box((x + k * 1.12, -1.17, 2.1), (0.25, 0.38, 0.56), dark, 0.12)
    box((x, -0.72, 1.96), (2.2, 2.02, 2.03), gold, 0.4)
    box((x, -0.72, 2.26), (2.25, 2.08, 1.18), "365378", 0.32)
    box((x, -1.68, 2.27), (1.97, 0.38, 1), cream, 0.18)
    box((x, -0.72, 2.89), (2.22, 2.07, 0.29), gold, 0.14)
    for k in (-1, 1):
        xx = x + k * 0.44 + 0.10
        zz = 2.27 + [0.09, -0.06, 0.1, -0.1, 0.11, -0.03][i]
        ball((xx, -1.87, zz), (0.32, 0.12, 0.48), dark)
        ball((xx + 0.054, -1.93, zz + 0.106), (0.105, 0.04, 0.112), snow)
        ball((xx - 0.05, -1.93, zz - 0.088), (0.043, 0.02, 0.042), snow)
        ball((x + k * 0.73, -1.737, 1.63), (0.36, 0.09, 0.16), "ff7947")
        ball((x + k * 0.76, -0.72, 3.1), (0.25, 0.26, 0.27), "ffb959")
        box((x + k * 0.77, -1.72, 1.14), (0.39, 0.23, 0.25), "fffaaa", 0.1)
    for j in range(-8, 9):
        ball(
            (x + j * 0.043, -1.744, 1.4 + (0.15 if i != 2 else -0.1) * (j / 8) ** 2),
            (0.084,) * 3,
            dark,
        )
    box((x, -1.66, 0.82), (2.05, 0.39, 0.32), "526487", 0.15)
    if not original:
        equipment(x, i)
        return
    box((x, 1.45, 1.97), (1.38, 1.86, 1.8), gold, 0.26)
    a = (x, 1.4, 2.5)
    end = [
        (0.36, 1, 4.35),
        (1.55, 0, 4.7),
        (1.55, 0, 6.25),
        (1.55, 0, 4.3),
        (-0.32, 1, 3.74),
        (-0.32, 1, 3.74),
    ][i]
    mid = Vector(a).lerp(Vector(end), 0.58)
    beam(a, end, 0.32, dark)
    beam(a, mid, 0.57, gold)
    ball(end, (0.48,) * 3, gold)
    if i < 4:
        for u in (-0.39, 0.39):
            box((1.55 + u, 0, 0.24), (0.32, 0.79, 0.48), wood)
        box((1.55, 0, 0.19), (1.65, 0.64, 0.23), "bd7550")
        z = 3.52 if i == 2 else 1.12
        sx = 2.12 if i == 2 else 1.55
        star(sx, 0, z, 0.93, 0.51 if i == 2 else 0)
    if 1 <= i <= 3:
        hook = (sx, 0, z + 1.28)
        for k in (-1, 1):
            beam(hook, (sx + k * 0.5, -0.15, z + 0.23), 0.063, red)
    else:
        hook = (end[0], end[1], end[2] - 0.75)
    beam(end, hook, 0.047, dark)
    for j in range(14):
        t = j * 0.31
        ball(
            (hook[0] - 0.121 * cos(t), hook[1], hook[2] - 0.121 * sin(t)),
            (0.09,) * 3,
            "536882",
        )


def bird():
    x = 0.44
    y = -2.23
    box((x, y, 0.62), (0.32, 0.36, 1.24), wood)
    box((x, y, 1.23), (1.23, 0.68, 0.14), wood)
    for a in range(12):
        ball((x + random.uniform(-0.49, 0.49), y - 0.19, 1.33), (0.064,) * 3, gold)
    ball((x, y, 1.65), (0.72, 0.57, 0.68), "995143")
    ball((x - 0.13, y - 0.12, 1.66), (0.55, 0.47, 0.56), "ff7530")
    ball((x, y, 1.96), (0.58, 0.53, 0.54), "ac5844")
    ball((x - 0.08, y - 0.25, 2), (0.11,) * 3, dark)
    ball((x - 0.34, y - 0.04, 1.95), (0.27, 0.22, 0.12), gold)
    ball((x + 0.19, y - 0.24, 1.72), (0.46, 0.16, 0.3), wood)
    beam((x + 0.21, y, 1.67), (x + 0.62, y, 1.86), 0.13, wood)


def light(p, power, col, size):
    b.ops.object.light_add(type="AREA", location=p)
    l = b.context.object
    l.data.energy = power
    l.data.color = rgb(col)
    l.data.shape = "DISK"
    l.data.size = size
    l.rotation_euler = (
        (Vector((0, 0, 1)) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    )


shots = [
    ((6, -14, 6.6), (0, 1, 2.85), 11),
    ((5, -6, 3.9), (-0.37, -0.6, 1.99), 6.8),
    ((4, -6, 10), (0, 0, 2.6), 8.3),
    ((-5, -8, 4.25), (-0.7, 0, 2.06), 7.35),
    ((1, -15, 2.45), (0.2, 2, 3.16), 10.3),
    ((0.4, -8, 2.5), (-0.62, -1.6, 2.01), 4.65),
]
index = int(args[2]) if len(args) > 2 else 4
role, title, *pages = (
    Path(__file__).with_name("masallar.txt").read_text().splitlines()[index].split("|")
)
original = index == 4
gold = {
    "Ambulans": "f9f8ec",
    "Kurtarma": "ed8041",
    "İtfaiye": "eb4939",
    "Polis": "3366be",
    "Mikser": "39aeac",
    "Kepçe": "fdb332",
    "Vinç": "ffac18",
}[role]
if not original:
    shots[1] = ((8, -3, 3), (-0.55, 0.63, 2.28), 4.4)
    shots[2] = ((1, -6, 14), (-1.4, -1.6, 1), 11)
    shots[3] = ((-6, -9, 4.7), (-1.2, 0, 1.96), 6.9)
    shots[4] = ((10, -11, 3.2), (-0.83, 1.4, 2.35), 9)
for i in map(int, args[3:] or range(6)):
    b.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    night = i >= 4
    random.seed(39 if index <= 5 else index * 6 + i)
    s = b.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 3 if w < 500 else 10
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 3
    s.render.resolution_x = w
    s.render.resolution_y = int(w * 1.26)
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 96
    s.view_settings.view_transform = "AgX" if b.app.version >= (4, 0, 0) else "Filmic"
    if b.app.version >= (4, 0, 0):
        s.view_settings.look = "AgX - Medium High Contrast"
    world = b.data.worlds.new("winter")
    s.world = world
    world.color = rgb("415392" if night else "a9dbff")
    box((0, 0, -0.25), (100, 100, 0.48), "d4e6ff" if night else snow)
    house(
        1.55,
        5,
        1.19,
        "b75149" if index <= 5 else ["32848c", "cd7252", "9b6380", "ae8049"][index % 4],
    )
    if original:
        box((1.55, 3, 5.7), (0.51, 0.52, 0.3), dark)
    if night and original:
        star(1.55, 2.9, 6.46, 0.93, 0)
        b.ops.object.light_add(type="POINT", location=(1.55, 2.2, 6.1))
        l = b.context.object
        l.data.energy = 340
        l.data.color = (1, 0.43, 0.09)
    for j in range(-3, 4):
        house(j * 4.6, 11, 0.77, ["599caa", "cc7570", "db9459"][j % 3])
    for x, y, h in [
        (-4, 4, 5),
        (-3, 3, 3),
        (4.6, 2, 4.2),
        (5, 4, 5.5),
        (-6, 2, 4),
        (7, 6, 6),
        (-1, 7, 6),
    ]:
        pine(x, y, h)
    for j in range(55):
        p = (random.uniform(-8, 8), random.uniform(-2, 7), random.uniform(0.5, 9))
        r = random.uniform(0.032, 0.095)
        if i == 2 and original:
            beam(p, Vector(p) + Vector((0.42, 0, 0.09)), 0.032, snow)
        else:
            ball(p, (r,) * 3, snow)
    vehicle(i)
    if not original:
        road(i)
    if 5 < index < 42:
        scenery(i)
    elif index <= 5 and i == 5:
        bird()
    light((-5, -5, 9), 510 if night else 1350, "ffdeac", 6)
    light((4, 4, 8), 690 if night else 1100, "96beff" if night else "ffcf84", 4)
    b.ops.object.camera_add()
    cam = b.context.object
    s.camera = cam
    pos, target, scale = shots[i]
    cam.location = pos
    cam.rotation_euler = (
        (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    )
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    if i == 4:
        cam.data.type = "PERSP"
        cam.data.lens = 57
    if i == 5:
        light((1, -5, 3), 245, "ffeedc", 3)
    s.render.filepath = str(out / f"{i+1:02}.jpg")
    b.ops.render.render(write_still=True)
