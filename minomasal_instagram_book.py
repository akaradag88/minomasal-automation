"""Offline-only Instagram book renderer. No publishing imports or credentials."""

import argparse, bisect, json, math, os, resource, subprocess, tempfile, time, wave
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import ImageColor
import minomasal as classic
from minomasal_asset_cache import save, valid_image, counters
from minomasal_book_layout import Book
from minomasal_book_effects import turn

DEFAULT = Path(__file__).with_name("minomasal_book_config.json")


def config(path=DEFAULT, **options):
    base = json.loads(DEFAULT.read_text())
    c = {
        **base,
        **json.loads(path.read_text()),
        **{k: v for k, v in options.items() if v is not None},
    }
    for k, v in c.items():
        if k not in base or (
            type(v) != type(base[k])
            and not (type(v) in (int, float) and type(base[k]) in (int, float))
        ):
            raise ValueError(f"Geçersiz ayar: {k}")
        if type(v) in (int, float) and not math.isfinite(v):
            raise ValueError(k)
    for k in ("paper_color", "text_color", "gold", "cloth", "background"):
        ImageColor.getrgb(c[k])
    if (c["width"], c["height"]) not in [(540, 960), (1080, 1920)] or c["fps"] not in (
        24,
        30,
    ):
        raise ValueError("Çözünürlük veya FPS hatalı")
    if (
        c["allow_generation"]
        or c["allow_paid_api"]
        or c["publish_enabled"]
        or not c["offline_mode"]
        or not c["reuse_assets"]
        or c["render_mode"] != "storybook"
    ):
        raise ValueError("Yalnız çevrimdışı önizleme")
    if (
        c["text_mode"] not in ("none", "subtitles", "storybook", "both")
        or c["page_turn_direction"] not in ("right_to_left", "left_to_right")
        or c["motion"]
        not in ("auto", "zoom_in", "zoom_out", "gentle_pan", "vertical_pan")
    ):
        raise ValueError("Metin, yön veya hareket ayarı geçersiz")
    for k, lo, hi in [
        ("safe_top", 130, 260),
        ("safe_right", 110, 240),
        ("safe_bottom", 260, 430),
        ("zoom_amount", 0, 0.08),
        ("music_volume", 0, 1),
        ("page_sound_volume", 0, 1),
        ("page_curl_strength", 0, 1),
        ("page_turn_duration", 0.4, 2),
        ("cover_duration", 1, 4),
        ("ending_duration", 1, 4),
        ("dissolve_duration", 0.2, 1),
    ]:
        if not lo <= c[k] <= hi:
            raise ValueError(f"{k}: {lo}–{hi}")
    if (
        not 0 < c["target_duration_min"] <= c["target_duration_max"]
        or c["default_scene_count"] < 1
    ):
        raise ValueError("Süre/sahne hedefi geçersiz")
    return c


def bounds(folder, texts, wav):
    total = classic.duration(wav)
    timing = folder / "ses_kesim.json"
    if timing.exists():
        data = json.loads(timing.read_text())
        cuts = data["cuts"]
        source = data.get("source", "ses_kesim.json")
        if abs(data.get("total", total) - total) > 0.1:
            raise ValueError("Kesimler bu sesle uyuşmuyor")
    else:
        cuts = classic.plan_cuts(texts, total, classic._silences(wav))
        source = "Tahmini: sessizlik ve kelime payı"
    times = [0, *cuts, total]
    if len(texts) + 1 != len(times) or any(not b > a for a, b in zip(times, times[1:])):
        raise ValueError("Kesimler eksik veya sırasız")
    return times, source


def sound(story, times, wav, tmp, c):
    total = times[-1]
    args = ["-i", wav]
    filters = "[1:a]aresample=48000,aformat=channel_layouts=stereo[voice];"
    label = "[voice]"
    if c["music_enabled"] and not story.get("mixed"):
        music = classic.make_scene_music(story, np.diff(times), tmp)
        args += ["-i", music]
        filters += f"[voice]asplit[v][side];[2:a]volume={c['music_volume']},afade=t=out:st={max(0,total-2)}:d=2[m];[m][side]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=300[duck];[v][duck]amix=inputs=2:duration=first:normalize=0[mix];"
        label = "[mix]"
    if c["page_sound_enabled"]:
        rng = np.random.default_rng(11)
        air = np.zeros(round(total * 48000), dtype=np.float32)
        events = times[1:-1] if c["page_turn_enabled"] else []
        if c["cover_enabled"]:
            events = [c["cover_duration"] * 0.72] + events
        if c["book_close_enabled"]:
            events += [total - 0.42]
        for t in events:
            i = int((t - 0.23) * 48000)
            x = rng.normal(size=22080)
            rustle = np.convolve(x, np.hanning(16) / 8, mode="same") - np.convolve(
                x, np.hanning(80) / 40, mode="same"
            )
            air[i : i + len(x)] += rustle * np.hanning(len(x)) * c["page_sound_volume"]
        fx = tmp / "paper.wav"
        with wave.open(str(fx), "wb") as f:
            f.setparams((1, 2, 48000, 0, "NONE", ""))
            f.writeframes((air.clip(-1, 1) * 32000).astype("<i2").tobytes())
        filters += (
            f"{label}[{1+len(args)//2}:a]amix=inputs=2:duration=first:normalize=0[fx];"
        )
        args += ["-i", fx]
        label = "[fx]"
    return args + [
        "-filter_complex",
        filters + label + "alimiter=limit=0.84:latency=1:level=0[a]",
        "-map",
        "0:v",
        "-map",
        "[a]",
    ]


def frames(story, images, times, c):
    book = Book(c, story["title"])
    scenes = story["scenes"]
    cover = c["cover_duration"] if c["cover_enabled"] else 0
    end = times[-1] - c["ending_duration"]
    d = c["page_turn_duration"] if c["page_turn_enabled"] else c["dissolve_duration"]

    @lru_cache(maxsize=3)
    def page(i):
        if i < 0:
            return book.page(images[0], kind="cover")
        if i == len(images):
            return book.page(images[-1], kind="end")
        if i > len(images):
            return book.page(None, kind="back")
        scene = scenes[i]
        text = (
            scene.get("caption", scene["narration"])
            if c["text_mode"] in ("storybook", "both")
            else ""
        )
        return book.page(images[i], text, i + 1)

    def span(i):
        return (
            times[i] + d / 2 if i else cover,
            times[i + 1] - d / 2 if i < len(images) - 1 else end,
        )

    if any(span(i)[0] >= span(i)[1] for i in range(len(images))):
        raise ValueError("Geçiş sürelerini kısaltın")

    @lru_cache(maxsize=4)
    def still(i, v):
        return page(i)(v)

    for k in range(round(times[-1] * c["fps"])):
        t = k / c["fps"]
        i = bisect.bisect_right(times, t) - 1
        a, b = span(i)
        if t < cover:
            p = t / cover
            yield (
                page(-1)(min(1, p / 0.52))
                if p < 0.52
                else turn(still(-1, 1), still(0, 0), (p - 0.52) / 0.48, c, "cover_open")
            )
        elif t >= end:
            q = (t - end) / c["ending_duration"]
            if q < 0.18:
                yield turn(
                    still(i, 1), still(len(images), 0), q / 0.18, c, "soft_dissolve"
                )
            elif q > 0.52 and c["book_close_enabled"]:
                yield turn(
                    still(len(images), 1),
                    still(len(images) + 1, 0),
                    (q - 0.52) / 0.48,
                    c,
                    "book_close",
                )
            else:
                yield page(len(images))(min(1, (q - 0.18) / 0.34))
        elif a <= t < b:
            yield page(i)((t - a) / (b - a))
        else:
            j = i if t < a else i + 1
            effect = (
                "page_turn_" + c["page_turn_direction"]
                if c["page_turn_enabled"]
                else "soft_dissolve"
            )
            yield turn(
                still(j - 1, 1), still(j, 0), 0.5 + (t - times[j]) / d, c, effect
            )


def render(folder, out, c):
    started = time.monotonic()
    out.mkdir(exist_ok=True, parents=True)
    path = out / "render_report.json"
    save(path, dict(status="pending", calls=counters(), cost=None))
    try:
        return _render(folder, out, c)
    except Exception as exc:
        report = json.loads(path.read_text())
        report.update(
            status=(
                "waiting_for_assets" if isinstance(exc, FileNotFoundError) else "failed"
            ),
            error=type(exc).__name__,
            elapsed=time.monotonic() - started,
        )
        save(path, report)
        raise


def _render(folder, out, c):
    start = time.monotonic()
    out.mkdir(exist_ok=True, parents=True)
    story = json.loads((folder / "hikaye.json").read_text())
    texts = [s["narration"] for s in story["scenes"]]
    images = [folder / "gorseller" / f"{i+1:02}.jpg" for i in range(len(texts))]
    missing = [p.name for p in images if not valid_image(p)]
    wav = folder / "ses_tam.wav"
    if not wav.is_file():
        missing.append(wav.name)
    report = dict(
        total=len(images),
        cached=sum(valid_image(p) for p in images),
        generated=0,
        failed=sum(not valid_image(p) for p in images),
        missing=missing,
        calls=counters(),
        cost=None,
        quota=None,
        status="waiting_for_assets",
    )
    save(out / "render_report.json", report)
    if missing:
        raise FileNotFoundError(", ".join(missing))
    if not texts or any(not t.strip() for t in texts):
        raise ValueError("Sahne metni eksik")
    times, source = bounds(folder, texts, wav)
    fps = c["fps"]
    with tempfile.TemporaryDirectory(dir=out) as td:
        tmp = Path(td).resolve()
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{c['width']}x{c['height']}",
            "-r",
            str(fps),
            "-i",
            "-",
        ]
        args += sound(story, times, wav.resolve(), tmp, c)
        if c["subtitle_enabled"] or c["text_mode"] in ("subtitles", "both"):
            cues = []
            for a, b, t in zip(times, times[1:], texts):
                cues.extend(
                    (a + x, a + y, z)
                    for x, y, z in classic.subtitle_groups([], t, b - a)
                )
            ass = tmp / "text.ass"
            classic.make_ass(ass, cues)
            ass.write_text(
                ass.read_text().replace(
                    "100,160,420", f"100,{c['safe_right']},{c['safe_bottom']+315}"
                )
            )
            args += ["-vf", "ass=text.ass"]
            report["subtitle_timing"] = "Sahne içi kelime payı"
        args += "-c:v libx264 -threads 4 -preset veryfast -crf 19 -pix_fmt yuv420p -movflags +faststart -c:a aac -ar 48000 -ac 2 -b:a 192k book.mp4".split()
        before = time.monotonic()
        with subprocess.Popen(args, cwd=tmp, stdin=subprocess.PIPE) as p:
            for frame in frames(story, images, times, c):
                p.stdin.write(memoryview(frame))
            p.stdin.close()
            if p.wait():
                raise RuntimeError("FFmpeg kodlama hatası")
        report.update(
            render_seconds=time.monotonic() - before,
            timing=source,
            cuts=times[1:-1],
            title=story["title"],
            audio_seconds=times[-1],
            mixed=story.get("mixed", False),
            target_duration=c["target_duration_min"]
            <= times[-1]
            <= c["target_duration_max"],
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        )
        from minomasal_render_report import verify

        verify(tmp / "book.mp4", times, c, out, report)
        (tmp / "book.mp4").replace(out / "instagram_book.mp4")
    report.update(elapsed=time.monotonic() - start, status="rendered")
    (out / "quality_report.md").write_text(
        "# "
        + report["title"]
        + "\n\n"
        + "\n".join(f"- {k} = {v}" for k, v in report.items())
        + "\n"
    )
    save(out / "render_report.json", report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--config", type=Path, default=DEFAULT)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--text", default=os.getenv("TEXT_MODE"))
    parser.add_argument("--turn", type=float)
    parser.add_argument("--mute-paper", action="store_true")
    a = parser.parse_args()
    c = config(a.config, text_mode=a.text, page_turn_duration=a.turn)
    if a.draft:
        c.update(width=540, height=960)
    if a.mute_paper:
        c["page_sound_enabled"] = False
    render(a.folder, a.output, c)
