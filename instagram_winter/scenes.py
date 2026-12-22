"""Gemini story illustrations shared by both renderers."""

import base64, hashlib, io, json, os, shutil
import requests
from PIL import Image, ImageChops, ImageStat

FLEET = {
    "Kepçe": ("Kuki", "#fdb332"),
    "İtfaiye": ("Lava", "#eb4939"),
    "Kurtarma": ("Atlas", "#ed8041"),
    "Polis": ("Poyraz", "#3366be"),
    "Vinç": ("Vini", "#ffbd42"),
    "Ambulans": ("Şifa", "#f9f8ec"),
    "Mikser": ("Miko", "#39aeac"),
}


MODEL = "gemini-3.1-flash-image"
ROLES = dict(
    zip(
        "Kepçe İtfaiye Kurtarma Polis Vinç Ambulans Mikser".split(),
        [
            "excavator",
            "ladder fire truck",
            "rescue truck",
            "police car",
            "mobile crane",
            "ambulance",
            "concrete mixer truck",
        ],
    )
)
SHOTS = [
    "Wide establishing landscape. Show the whole hero in three-quarter view discovering the story's first situation.",
    "Extreme detail of the problem or discovery in its surroundings. Keep the hero outside the frame unless essential.",
    "Bird's-eye view showing spatial relations and the team's plan or preparations.",
    "Dynamic ground-level diagonal view from the opposite side, emphasizing the mechanism or action.",
    "Reverse angle at the beneficiary's height. Focus on the changed situation, clearly showing the outcome.",
    "Intimate twilight portrait connecting the hero's expression with the lesson. Visualize the question without words.",
]
LAVA = [
    "From behind Lava's shoulder look up through a fork in the snowy tree at a hint of red overhead. Show Lava's face in profile and full vehicle.",
    "Macro: a red diamond kite with a golden bow tail tangled on a frosty branch against blue sky. No truck.",
    "Straight down over the park: helpers lead everyone beyond a ring of cones, Lava parked outside the canopy.",
    "Look up the long silver ladder extending from Lava toward the red kite on the highest branch.",
    "From the treetop looking out over roofs, the freed red kite floats clear, golden bows fluttering above the lowered ladder.",
    "At a garden gate a child points up while asking an adult for help. Lava smiles nearby, ladder folded.",
]


def prompt(row, i):
    role, title, pages = row
    name, color = FLEET[role]
    shot = (LAVA if title == "Lava ve Uzun Merdiven" else SHOTS)[i]
    return f"""Create ONE full-bleed portrait picture book illustration, hand-painted gouache, textured paper, luminous snowy Turkish town, warm amber lights and cool blue shadows. No lettering, labels, logos, captions, panels or borders. Keep important details within central 75%.
Hero identity when visible: {ROLES[role]}, {name}, body {color}, round windshield eyes, smiling bumper, rounded wheels. {('Use attached page ONLY for identical hero design and palette. Completely restage scenery, camera, scale and pose.' if i else '')}
Full Turkish story for continuity only: {title}. {' '.join(pages)}
Depict ONLY beat {i+1}: {pages[i]}
Staging: {shot} Make the event the main subject. Follow the text over generic staging. No unrelated props or spoilers."""


def generate(key, description, ref=None, model=MODEL):
    parts = [{"text": description}]
    if ref:
        parts.append(
            {
                "inlineData": {
                    "mimeType": "image/jpeg",
                    "data": base64.b64encode(ref).decode(),
                }
            }
        )
    try:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key.strip()},
            json={
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {
                    "responseModalities": ["TEXT", "IMAGE"],
                    "imageConfig": {"aspectRatio": "3:4"},
                },
            },
            allow_redirects=False,
            timeout=120,
        )
    except requests.RequestException:
        raise RuntimeError("Gemini bağlantı hatası") from None
    if r.status_code != 200:
        reason = (
            "ücretsiz kota sıfır"
            if "free_tier" in r.text.lower() and "limit: 0" in r.text.lower()
            else "kota" if r.status_code == 429 else "istek reddedildi"
        )
        raise RuntimeError(f"Gemini HTTP {r.status_code} {reason}")
    for candidate in r.json().get("candidates", []):
        for p in candidate.get("content", {}).get("parts", []):
            data = p.get("inlineData", {})
            if not p.get("thought") and data.get("mimeType", "").startswith("image/"):
                return base64.b64decode(data["data"], validate=True)
    raise RuntimeError("Gemini görsel döndürmedi")


def provider():
    value = os.getenv("MINOMASAL_IMAGE_PROVIDER") or "local"
    if value not in ("gemini", "local"):
        raise ValueError("Görsel sağlayıcısı geçersiz")
    return value


def frames(row, folder, generate_missing=False):
    model = os.getenv("GEMINI_IMAGE_MODEL") or MODEL
    if model not in (MODEL, "gemini-2.5-flash-image", "gemini-3.1-flash-lite-image"):
        raise ValueError("Geçersiz görsel modeli")
    prompts = [prompt(row, i) for i in range(6)]
    digest = lambda b: hashlib.sha256(b).hexdigest()
    root = folder / "illustrations" / digest(json.dumps([model, prompts]).encode())
    root.mkdir(parents=True, exist_ok=True)
    ref = None
    previews = []
    for i, desc in enumerate(prompts):
        path = root / f"{i+1:02}-{digest(ref or b'')}.jpg"
        checksum = path.with_suffix(".sha256")
        fresh = not (
            path.exists()
            and checksum.exists()
            and checksum.read_text() == digest(path.read_bytes())
        )
        if fresh:
            if not generate_missing:
                raise RuntimeError("Gemini sahnesi eksik")
            key = (
                os.getenv("GEMINI_IMAGE_API_KEY", "").strip()
                or os.getenv("GEMINI_API_KEY", "").strip()
            )
            if not key:
                raise RuntimeError("Gemini anahtarı eksik")
            raw = generate(key, desc, ref, model)
        else:
            raw = path.read_bytes()
        with Image.open(io.BytesIO(raw)) as im:
            if im.width < 480 or not 0.68 <= im.width / im.height <= 0.82:
                raise ValueError("Sahne boyutu uygun değil")
            rgb = im.convert("RGB")
        thumb = rgb.resize((32, 32))
        for old in previews:
            if max(ImageStat.Stat(ImageChops.difference(old, thumb)).mean) < 6:
                raise ValueError(f"Benzer sahne {i+1}")
        previews.append(thumb)
        if fresh:
            rgb.save(path, quality=95)
            checksum.write_text(digest(path.read_bytes()))
        if not i:
            ref = path.read_bytes()
        if not generate_missing:
            shutil.copyfile(path, folder / "gorseller" / f"{i+1:02}.jpg")
