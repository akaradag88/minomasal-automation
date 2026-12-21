"""One Turkish Gemini TTS request per book. Never put credentials in a URL."""

import base64
import json
import hashlib
import os
import wave
from pathlib import Path

import numpy as np
import requests

URL = "https://generativelanguage.googleapis.com/v1beta/models"
MODELS = ("gemini-2.5-flash-preview-tts", "gemini-3.1-flash-tts-preview")
VOICE = "Leda"
STYLE = """Aşağıdaki masalı Türkçe olarak genç, sıcak, neşeli ve yumuşak bir sesle anlat.
Dört ile sekiz yaşındaki çocuklar için acele etmeden, sözcükleri anlaşılır söyle.
Sadece verilen başlığı ve masalı aynen oku. Başlıktan sonra kısa bir nefes al.
Her paragrafın ardından bir saniye durakla. Son soruyu merakla sor."""


def available(headers):
    for model in MODELS:
        response = requests.get(
            f"{URL}/{model}", headers=headers, timeout=25, allow_redirects=False
        )
        if response.status_code == 404:
            continue
        if response.status_code != 200:
            raise RuntimeError(f"Gemini model erişimi HTTP {response.status_code}")
        if "generateContent" in response.json().get("supportedGenerationMethods", []):
            return model
    raise RuntimeError("Desteklenen Gemini Flash TTS modeli bulunamadı")


def synthesize(texts, dest):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GitHub Actions GEMINI_API_KEY eksik")
    headers = {"x-goog-api-key": key}
    model = available(headers)
    print(f"::notice::Gemini {model} / {VOICE} (Youthful)")
    prompt = STYLE + "\n\n" + "\n\n".join(texts)
    data = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}
            },
        },
    }
    res = requests.post(
        f"{URL}/{model}:generateContent",
        headers=headers,
        json=data,
        timeout=180,
        allow_redirects=False,
    )
    if res.status_code != 200:
        raise RuntimeError(
            f"Gemini Leda seslendirme HTTP {res.status_code}. Otomatik tekrar yok."
        )
    cand = res.json()["candidates"][0]
    if cand.get("finishReason") != "STOP":
        raise RuntimeError("Seslendirme tamamlanmadı")
    audio = cand["content"]["parts"][0]["inlineData"]
    mime = audio["mimeType"].lower()
    if not mime.startswith(("audio/l16", "audio/pcm")) or "rate=24000" not in mime:
        raise RuntimeError("Beklenmeyen Gemini ses biçimi")
    raw = base64.b64decode(audio["data"], validate=True)
    samples = np.frombuffer(raw, dtype="<i2")
    if not 12 * 24000 <= samples.size <= 95 * 24000 or np.std(samples) < 80:
        raise RuntimeError("Leda ses uzunluğu veya ses seviyesi geçersiz")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as f:
        f.setparams((1, 2, 24000, 0, "NONE", ""))
        f.writeframes(bytes(24000) + raw + bytes(96000))
    tmp.replace(dest)
    dest.with_name("leda.json").write_text(
        json.dumps(
            dict(
                voice=VOICE,
                model=model,
                texts=texts,
                digest=hashlib.sha256(dest.read_bytes()).hexdigest(),
            )
        )
    )


def verify(dest, texts):
    record = json.loads(dest.with_name("leda.json").read_text())
    if (
        record.get("texts") != texts
        or record.get("voice") != VOICE
        or record.get("model") not in MODELS
        or record.get("digest") != hashlib.sha256(dest.read_bytes()).hexdigest()
    ):
        raise RuntimeError("Leda kaydı eşleşmiyor")


def timing(path, texts):
    from minomasal import duration, _silences, plan_cuts

    total = duration(path)
    silences = _silences(path)
    cuts = plan_cuts(texts, total, silences)
    if (
        len(cuts) != len(texts) - 1
        or cuts[0] <= 3
        or total - cuts[-1] <= 2.5
        or min(np.diff(cuts)) <= 1
    ):
        raise RuntimeError("Ses ve sayfa zamanlaması uyuşmuyor")
    return dict(
        cuts=cuts, total=total, source="Gemini Leda • sessizlik ve metin uzunluğu"
    )


if __name__ == "__main__":
    from calendar_book import calendar
    from datetime import date

    day = date.fromisoformat(os.environ["DAY"])
    _, title, pages = calendar()[day]
    try:
        synthesize([title + ".", *pages], Path("winter") / str(day) / "ses_tam.wav")
    except RuntimeError as error:
        print(f"::error::{error}")
        raise SystemExit(1)
    except Exception as error:
        print(f"::error::Gemini yanıtı doğrulanamadı ({type(error).__name__})")
        raise SystemExit(1)
