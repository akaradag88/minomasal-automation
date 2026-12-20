import subprocess, json, re, hashlib
from PIL import Image
import cv2


def probe(path):
    streams = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", path]
        )
    )["streams"]
    v, a = streams
    return dict(
        width=v["width"],
        height=v["height"],
        fps=v["r_frame_rate"],
        codec=v["codec_name"],
        pixel=v["pix_fmt"],
        audio=a["codec_name"],
        rate=a["sample_rate"],
        channels=a["channels"],
        frames=int(v["nb_frames"]),
        video_duration=float(v["duration"]),
        audio_duration=float(a["duration"]),
    )


def verify(path, times, c, out, report):
    info = probe(path)
    fps = c["fps"]
    expected = dict(
        width=c["width"],
        height=c["height"],
        fps=f"{fps}/1",
        codec="h264",
        pixel="yuv420p",
        audio="aac",
        rate="48000",
        channels=2,
        frames=round(times[-1] * fps),
    )
    delta = abs(info["video_duration"] - info["audio_duration"])
    if (
        any(info[k] != v for k, v in expected.items())
        or delta > 1 / fps + 0.002
        or abs(info["audio_duration"] - times[-1]) > 0.03
    ):
        raise ValueError(info)
    data = path.read_bytes()
    report.update(
        info, av_delta=delta, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data)
    )
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-xerror",
            "-i",
            path,
            "-vf",
            "scale=270:480,blackdetect=d=0.03,freezedetect=n=-60dB:d=2",
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    peak = float(re.search(r"max_volume: ([-.0-9]+)", result.stderr)[1])
    report.update(
        peak_db=peak,
        black=result.stderr.count("black_start:"),
        freeze=result.stderr.count("freeze_start:"),
    )
    if peak >= 0 or report["black"] or data.index(b"moov") > data.index(b"mdat"):
        raise ValueError(report)
    sheet = Image.new("RGB", (180 * 5, 320 * (len(times))))
    d = c["page_turn_duration"] / 2
    rows = (
        [[0, 1.5, 1.8, 2, 2.6]]
        + [[t + x * d for x in (-1, -0.32, 0, 0.32, 1)] for t in times[1:-1]]
        + [[times[-1] - x for x in (2.3, 1.5, 0.6, 0.4, 0.08)]]
    )
    cap = cv2.VideoCapture(str(path))
    for i, row in enumerate(rows):
        for j, t in enumerate(row):
            cap.set(cv2.CAP_PROP_POS_FRAMES, round(t * fps))
            ok, bgr = cap.read()
            if not ok:
                raise ValueError(t)
            sheet.paste(
                Image.fromarray(
                    cv2.resize(bgr, (180, 320), interpolation=cv2.INTER_AREA)[
                        :, :, ::-1
                    ]
                ),
                (180 * j, 320 * i),
            )
    cap.release()
    sheet.save(out / "preview_contact_sheet.jpg", quality=93)
