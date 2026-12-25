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
        node.inputs["Emission Color"].default_value = col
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


def vini(i):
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
    box((x, -0.72, 2.89), (2.22, 2.07, 0.29), "ffbe29", 0.14)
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
for i in map(int, args[2:] or range(6)):
    b.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    night = i >= 4
    random.seed(39)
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
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    world = b.data.worlds.new("winter")
    s.world = world
    world.color = rgb("415392" if night else "a9dbff")
    box((0, 0, -0.25), (100, 100, 0.48), "d4e6ff" if night else snow)
    house(1.55, 5, 1.19, "b75149")
    box((1.55, 3, 5.7), (0.51, 0.52, 0.3), dark)
    if night:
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
        if i == 2:
            beam(p, Vector(p) + Vector((0.42, 0, 0.09)), 0.032, snow)
        else:
            ball(p, (r,) * 3, snow)
    vini(i)
    if i == 5:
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
