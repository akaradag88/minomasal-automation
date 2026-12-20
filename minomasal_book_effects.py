"""Arc-length paper strips. Project each strip into screen space, showing the
returning branch of the fold in preference to the flat part underneath it."""

import numpy as np
import cv2
from PIL.ImageColor import getrgb


def geometry(t, strength, rigid):
    u = np.linspace(0, 1, 321)
    v = np.linspace(0, 1, 129)[:, None]
    # Trailing edge starts at the lower right, then the fold straightens.
    phase = t * t * (3 - 2 * t)
    width = 0.85 - 0.58 * strength
    bend = (
        u - (1 + width) * (1 - phase) + width + 0.23 * (v - 0.5) * np.sin(np.pi * t)
    ) / width
    angle = np.pi * np.clip(bend, 0, 1)
    if rigid:
        angle = np.full_like(angle, np.pi * phase)

    def integral(f):
        return np.c_[np.zeros(len(f)), np.cumsum((f[:, 1:] + f[:, :-1]) / 640, axis=1)]

    z = integral(np.sin(angle))
    scale = 1 / (1 - 0.23 * z)
    return u, integral(np.cos(angle)) * scale, scale, angle, z


def turn(old, new, t, c, effect="page_turn_right_to_left"):
    if t <= 0:
        return old
    if t >= 1:
        return new
    if effect == "book_close":
        return turn(new, old, 1 - t, c, "cover_open")
    if effect in ("soft_dissolve", "gentle_fade"):
        return cv2.addWeighted(old, 1 - t, new, t, 0)
    if effect == "page_turn_left_to_right":
        return turn(old[:, ::-1], new[:, ::-1], t, c)[:, ::-1].copy()
    h, w = old.shape[:2]
    u, x, s, a, z = geometry(t, c["page_curl_strength"], effect == "cover_open")
    # Inverse texture coordinates on the monotone front and back branches.
    grid = np.linspace(-0.06, 1.08, 321)
    maps = []
    for xx, ss, aa, zz in zip(x, s, a, z):
        crest = xx.argmax()
        back = (grid >= xx[-1]) & (grid <= xx[crest]) & (crest < len(u) - 1)

        def lookup(values):
            return np.where(
                back,
                np.interp(grid, xx[crest:][::-1], values[crest:][::-1]),
                np.interp(grid, xx[: crest + 1], values[: crest + 1]),
            )

        maps.append(np.stack([lookup(u), lookup(ss), lookup(aa), lookup(zz)], axis=-1))
    # Work only over the book footprint.
    X = (np.arange(w, dtype=np.float32) / w - 0.055) / 0.896
    Y = np.arange(h, dtype=np.float32)[:, None] / h
    mx, my = np.broadcast_arrays((X + 0.06) * 320 / 1.14, Y * 128)
    U, S, A, Z = cv2.split(cv2.remap(np.float32(maps), mx, my, cv2.INTER_LINEAR))
    edge = cv2.resize(x.max(axis=1).astype("float32"), (1, h))
    tip = cv2.resize(x[:, -1].astype("float32"), (1, h))
    sy = (Y - 0.5) / S + 0.5
    page = (X <= edge) & (X >= np.minimum(0, tip)) & (sy > 0.025) & (sy < 0.952)
    texture = cv2.remap(old, (0.055 + 0.896 * U) * w, sy * h, cv2.INTER_LINEAR)
    reverse = (X >= tip) & (tip < edge)
    # Printed paper seen through the reverse, lit by a soft overhead source.
    tint = np.float32(getrgb(c["paper_color"]))
    texture[reverse] = texture[reverse] * 0.065 + tint * 0.935
    light = 0.89 + 0.11 * np.cos(A) + 0.22 * np.sin(A * 2) - 0.1 * Z
    texture = cv2.multiply(texture, cv2.merge([light] * 3), dtype=cv2.CV_8U)
    out = new.copy()
    if c["page_shadow_enabled"]:
        shadow = cv2.GaussianBlur(
            cv2.resize(page.astype("float32"), (w // 8, h // 8)),
            (0, 0),
            1 + 3 * np.sin(np.pi * t),
        )
        shadow = np.roll(shadow, int(w * 0.04 * np.sin(np.pi * t) / 8), axis=1)
        dim = 1 - 0.37 * cv2.resize(shadow, (w, h)) * np.sin(np.pi * t)
        out = cv2.multiply(new, cv2.merge([dim.astype("float32")] * 3), dtype=cv2.CV_8U)
    out[page] = texture[page]
    rim = (np.abs(X - tip) < 0.002) & page
    out[rim] = tint * 0.87
    return out
