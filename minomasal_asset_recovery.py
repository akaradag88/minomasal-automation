"""Recover the authorized release of story 31. No network access."""

import hashlib, subprocess, sys
from pathlib import Path
from minomasal_asset_cache import save, valid_image

DIGEST = "7fe0983c5327a202d9903b1f4ae04f0a29681e7a9ceb7aebce22f73ceab5dfda"
CUTS = [8.12, 14.47, 21.97, 27.74, 34.66, 42.76, 49.64, 56.01, 61.20]
# Short editorial captions, not a verbatim transcript.
CAPTIONS = [
    "Kitty bahçede durdu. Mavi ile Minik ne güzel konuşuyordu!",
    "“Onu ben de görebilirim,” dedi Kitty sertçe.",
    "Mavi sustu. Kitty sözünü bitirene kadar bekledi.",
    "Aslan, Kitty’nin yanına oturdu. Acele etmeden bekledi.",
    "Kitty derin bir nefes aldı. “Kıskandım,” dedi.",
    "Minik gülümsedi. “Birlikte oynayalım mı?”",
    "Kitty artık itişmedi. Oyunda herkesin bir sırası vardı.",
    "Top yuvarlanınca Kitty koşup onu geri getirdi.",
    "Kitty durdu, sonra arkadaşlarını dinledi.",
    "Sen birini kıskandığında ona nasıl söylerdin?",
]


def recover(source, folder):
    if hashlib.sha256(source.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("31 numaralı kaynak video doğrulanamadı")
    images = folder / "gorseller"
    images.mkdir(parents=True, exist_ok=True)

    def extract(file, *options, seek=0):
        tmp = file.with_name("partial" + file.suffix)
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-y",
                "-ss",
                str(seek),
                "-i",
                source,
                *options,
                tmp,
            ],
            check=True,
        )
        tmp.replace(file)

    for i, t in enumerate([0] + CUTS, 1):
        f = images / f"{i:02}.jpg"
        if not valid_image(f):
            extract(
                f,
                "-frames:v",
                "1",
                "-vf",
                "crop=1080:1110:0:0" if i == 9 else "crop=1080:1410:0:0",
                "-q:v",
                "1",
                seek=[
                    7.5,
                    13.33,
                    21.62,
                    27.29,
                    34.33,
                    40.08,
                    48.79,
                    54.25,
                    57.25,
                    68.33,
                ][i - 1],
            )
    wav = folder / "ses_tam.wav"
    import wave

    def valid_audio():
        try:
            with wave.open(str(wav)) as f:
                return (
                    abs(f.getnframes() / f.getframerate() - 68.698) < 0.03
                    and len(f.readframes(f.getnframes())) == f.getnframes() * 4
                )
        except (OSError, EOFError, wave.Error):
            return False

    if not valid_audio():
        extract(wav, "-vn", "-af", "aresample=48000:async=1000:first_pts=0", "-ac", "2")
    save(folder / "ses_kesim.json", dict(cuts=CUTS, source="Video kararmaları"))
    save(
        folder / "hikaye.json",
        dict(
            title="Kıskanç Küçük Kedi",
            mixed=True,
            source=DIGEST,
            scenes=[dict(narration=t) for t in CAPTIONS],
        ),
    )


if __name__ == "__main__":
    recover(*map(Path, sys.argv[1:]))
