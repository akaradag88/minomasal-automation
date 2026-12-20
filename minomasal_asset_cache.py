"""Local, content-addressed production cache. Never store request headers."""

import hashlib, inspect, io, json, os, time, wave
from functools import wraps
from pathlib import Path
from PIL import Image


class Quota(Exception):
    pass


def check_limit(status, message):
    m = message.lower().replace("_", " ")
    if any(
        x in m
        for x in ("4006", "neuron", "daily", "per day", "perday", "resource exhausted")
    ) and not ("per minute" in m and "daily" not in m):
        raise Quota(
            "Kota tükendi veya kaynak sınırı bildirildi. Kullanımı kontrol edin."
        )
    return status == 429


def guard():
    if (
        os.getenv("MINOMASAL_OFFLINE_MODE", "").lower() == "true"
        or os.getenv("MINOMASAL_ALLOW_GENERATION", "true").lower() != "true"
        or os.getenv("MINOMASAL_ALLOW_PAID_API", "").lower() == "false"
    ):
        raise FileNotFoundError("Çevrimdışı üretim kapalı, önbellekte varlık yok")


def key(value):
    def encode(x):
        if isinstance(x, Image.Image):
            return [x.size, x.mode, key(x.tobytes())]
        if isinstance(x, bytes):
            return hashlib.sha256(x).hexdigest()
        raise TypeError(type(x))

    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=encode).encode()
    ).hexdigest()


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def save(path, obj):
    atomic(path, json.dumps(obj, ensure_ascii=False, indent=2).encode())


def valid_image(path):
    try:
        with Image.open(path) as im:
            im.load()
            return min(im.size) > 0
    except (OSError, ValueError):
        return False


def cached(kind, settings):
    def deco(fn):
        @wraps(fn)
        def call(*args, **kwargs):
            params = inspect.signature(fn).bind(*args, **kwargs)
            params.apply_defaults()
            params.arguments.pop("key", None)
            identity = [inspect.getsource(fn), settings(), params.arguments]
            path = fn.__globals__["ROOT"] / "objects" / kind / key(identity)

            def decode(raw):
                if kind == "image":
                    return Image.open(io.BytesIO(raw)).convert("RGB")
                if kind == "tts":
                    with wave.open(io.BytesIO(raw)) as f:
                        n = f.getnframes()
                        if (
                            not n
                            or len(f.readframes(n))
                            != n * f.getsampwidth() * f.getnchannels()
                        ):
                            raise ValueError("Eksik WAV")
                    return raw
                return json.loads(raw)

            if path.exists() and os.getenv("MINOMASAL_REUSE_ASSETS", "true") == "true":
                try:
                    data = path.read_bytes()
                    if data[:64] == hashlib.sha256(data[64:]).hexdigest().encode():
                        return decode(data[64:])
                except (ValueError, OSError, wave.Error, EOFError):
                    pass
            guard()
            result = fn(*args, **kwargs)
            if kind == "qc" and result[0] is None:
                return result
            if kind == "image":
                buf = io.BytesIO()
                result.save(buf, "PNG")
                raw = buf.getvalue()
            elif kind == "tts":
                raw = result
            else:
                raw = json.dumps(result).encode()
            decode(raw)
            atomic(path, hashlib.sha256(raw).hexdigest().encode() + raw)
            return result

        return call

    return deco


def counters():
    return dict(image=0, text=0, tts=0, qc=0)


calls = counters()


def state(folder, n, status, initial, started, render=0):
    done = [
        i for i in range(1, n + 1) if valid_image(folder / "gorseller" / f"{i:02}.jpg")
    ]
    missing = sorted(set(range(1, n + 1)) - set(done))
    save(
        folder / "production.json",
        dict(
            status=status,
            total=n,
            completed=done,
            missing=missing,
            cached=len(initial),
            generated=len(set(done) - initial),
            failed=missing[:1] if status in ("failed", "quota_exceeded") else [],
            calls=calls,
            elapsed=time.monotonic() - started,
            render_seconds=render,
            cost=None,
        ),
    )
