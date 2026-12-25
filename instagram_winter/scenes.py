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


DETAILS = {
    "Kepçe": "a sunflower-yellow excavator with two black tracks, a jointed hydraulic arm and a single curved digging bucket",
    "İtfaiye": "a cherry-red fire truck with a cream cab roof, a silver telescoping ladder on a swivel base and a coiled hose",
    "Kurtarma": "a tangerine rescue truck with chunky snow tires, a front winch and a compact roof rack",
    "Polis": "a cobalt-blue and white patrol car with a short rounded hood and a red and blue roof light bar",
    "Vinç": "a honey-yellow mobile crane with a rounded cab, three axles, black tires, a single telescoping boom and one silver hook on a cable",
    "Ambulans": "a pearl-white ambulance with a coral side stripe, a raised rear cabin and two blue roof lights",
    "Mikser": "a mint-teal concrete mixer with a cream spiral on a pear-shaped rotating drum and a short rear chute",
}
VINI = [
    "Wide view from a snowy hillside at sunrise. A small village hall has an empty round mounting socket at the center of its roof ridge. Vini studies it from the courtyard below with curious eyes. A golden five-point star rests on a wooden cradle.",
    "From beside the wooden cradle, look along the gleaming golden star toward Vini’s eager face. A short red sling joins the top point to the hook. The star is still on the ground.",
    "Look down from the roof edge. A gust sweeps loose snow sideways. The suspended star twists in its red sling over the empty courtyard. Vini watches with wide, worried eyes, outriggers planted.",
    "Ground-level side view beside the wooden cradle. The star is resting safely on its supports again. The cable hangs slack. Vini waits patiently as a scarf on a distant fence flutters in the wind.",
    "At blue hour look up past the softly lit windows. The golden star now glows in the roof socket above the still snowy village. Vini smiles with relief far below, boom retracted, hook empty.",
    "Close view at the quiet courtyard gate. Vini watches a tiny robin wait for its turn at a feeder, eyes soft and thoughtful. The single mounted star shines out of focus in the distance.",
]


def prompt(row, i):
    role, title, pages = row
    name, color = FLEET[role]
    shot = {"Lava ve Uzun Merdiven": LAVA, "Vini ve Yıldızlı Çatı": VINI}.get(
        title, SHOTS
    )[i]
    reference = (
        "If a reference is attached, match only its vehicle design, proportions and palette. Restage the action and camera."
        if i
        else ""
    )
    return f"""Warm, soft 3D children's storybook illustration, pastel colors, gentle natural light, rounded cute shapes. Vertical 9:16. One full-bleed image with softly shaded toy-like surfaces and a layered winter landscape.
{shot}
Character guide when visible: {name} is {DETAILS[role]}, body color {color}, expressive cockpit windshield eyes and a small curved bumper mouth. Keep the same parts, proportions and colors. {reference}
Turkish story context only: {title}. {' '.join(pages)}
Illustrate only beat {i+1}: {pages[i]}
Show this precise action in its own setting. Express the emotion through gaze and posture. Keep key details within the middle 70% of the height for the book crop. No text, no numbers, no lettering, no logos, no watermarks, no captions, no borders or panels."""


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
                    "imageConfig": {"aspectRatio": "9:16"},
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
            if im.width < 480 or not 0.53 <= im.width / im.height <= 0.59:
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
