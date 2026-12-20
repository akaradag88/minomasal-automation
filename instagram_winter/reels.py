"""Instagram-only publishing. Never expose the upload or access token in logs."""

import hashlib, json, os, sys, time, subprocess, re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
import requests

API = "https://graph.facebook.com/v26.0"
ROOT = Path(__file__).resolve().parent
FIRST = date(2026, 12, 21)
LAST = date(2027, 2, 1)
INTRO = "2026-12-20"


def select(now, event):
    day = now.date()
    if event == "push" and day.isoformat() != INTRO:
        return None
    if day.isoformat() == INTRO:
        return INTRO
    if FIRST <= day <= LAST and now.hour >= 19:
        return day.isoformat()
    return None


def metadata(day):
    if day == INTRO:
        return "Kıskanç Küçük Kedi", "Kitty kıskanınca ne yaptı? 🐾"
    idx = (date.fromisoformat(day) - FIRST).days
    if not 0 <= idx < 43:
        raise ValueError("Takvim dışı")
    role, title, *pages = (
        (ROOT / "masallar.txt").read_text().splitlines()[idx].split("|")
    )
    return title, pages[-1]


def meta_request(method, url, token, **kwargs):
    try:
        response = requests.request(
            method,
            url,
            headers={"Authorization": "Bearer " + token},
            allow_redirects=False,
            timeout=120,
            **kwargs,
        )
        result = response.json()
    except (ValueError, requests.RequestException):
        raise RuntimeError("Meta bağlantısı veya yanıtı doğrulanamadı") from None
    if not response.ok or "error" in result:
        error = result.get("error", {})
        raise RuntimeError(
            f"Meta HTTP {response.status_code}, kod {error.get('code')}, alt kod {error.get('error_subcode')}"
        )
    return result


def upload(file, day):
    title, question = metadata(day)
    report = json.loads(file.with_name("render_report.json").read_text())
    if (
        report["title"] != title
        or report["status"] != "rendered"
        or report["black"]
        or report["freeze"]
        or (report["width"], report["height"]) != (1080, 1920)
        or report["av_delta"] > 0.044
        or hashlib.sha256(file.read_bytes()).hexdigest() != report["sha256"]
    ):
        raise RuntimeError("Geçersiz video")
    # Keep every H.264 packet intact. Leave headroom under the 128 kbit/s AAC target.
    original = file
    file = original.with_name("reels.mp4")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            original,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "120k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            file,
        ],
        check=True,
    )
    token = os.environ["INSTAGRAM_ACCESS_TOKEN"]
    user = os.environ["INSTAGRAM_USER_ID"]
    if not user.isdigit() or not token:
        raise RuntimeError("Instagram bağlantısı eksik")
    caption = f"{title} 📖\n\n{question}\n\n#MinoMasal #ÇocukMasalları #MasalKitabı"
    created = meta_request(
        "POST",
        f"{API}/{user}/media",
        token,
        data=dict(
            media_type="REELS",
            upload_type="resumable",
            thumb_offset=3000,
            caption=caption,
        ),
    )
    container = created["id"]
    uri = created.get(
        "uri", f"https://rupload.facebook.com/ig-api-upload/v26.0/{container}"
    )
    parsed = urlparse(uri)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "rupload.facebook.com"
        or not parsed.path.endswith("/" + container)
    ):
        raise RuntimeError("Beklenmeyen Meta yükleme adresi")
    # One bounded byte buffer avoids file streaming backpressure during rupload.
    data = file.read_bytes()
    try:
        r = requests.post(
            uri,
            data=data,
            headers={
                "Authorization": "OAuth " + token,
                "offset": "0",
                "file_size": str(len(data)),
                "Content-Length": str(len(data)),
                "Content-Type": "application/octet-stream",
            },
            timeout=240,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise RuntimeError("Meta aktarım bağlantısı başarısız") from None
    try:
        reply = r.json()
    except ValueError:
        reply = {}
    if not r.ok or not reply.get("success"):
        # A rejected/late response may still leave an accepted media container.
        status = meta_request(
            "GET", f"{API}/{container}", token, params={"fields": "status_code"}
        )["status_code"]
        if status == "FINISHED":
            return container
        error = reply.get("error", reply)
        if not isinstance(error, dict):
            error = {}
        codes = [
            str(error[k])
            for k in ("code", "error_subcode", "error_code")
            if str(error.get(k, "")).isdigit()
        ]
        # Report known diagnostic vocabulary only. Never print raw errors/credentials.
        hints = [
            x
            for x in (
                "timeout",
                "timed out",
                "invalid",
                "token",
                "oauth",
                "permissions",
                "upload",
                "file_size",
                "format",
                "offset",
                "size",
                "header",
                "length",
                "server",
                "session",
                "video",
                "retry",
                "request",
                "unsupported",
                "processing",
                "expired",
                "limit",
                "binary",
                "missing",
                "application",
                "not authorized",
                "transient",
                "retriable",
                "data",
                "failed",
                "connection",
                "network",
                "unknown",
                "parameter",
                "not allowed",
                "blocked",
            )
            if x in r.text.lower()
        ]
        raise RuntimeError(
            f"Meta HTTP {r.status_code}, {status}, kod {','.join(codes)}, {','.join(hints)}"
        )
    for _ in range(25):
        detail = meta_request(
            "GET", f"{API}/{container}", token, params={"fields": "status_code,status"}
        )
        status = detail["status_code"]
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED", "PUBLISHED"):
            codes = re.findall(r"\b[0-9]{3,8}\b", detail.get("status", ""))
            raise RuntimeError("Instagram durumu " + status + " kod " + ",".join(codes))
        time.sleep(20)
    else:
        raise RuntimeError("İşleme zaman aşımı")
    return container


def publish(container):
    if not container.isdigit():
        raise ValueError("Geçersiz kayıt")
    token = os.environ["INSTAGRAM_ACCESS_TOKEN"]
    user = os.environ["INSTAGRAM_USER_ID"]
    post = meta_request(
        "POST", f"{API}/{user}/media_publish", token, data={"creation_id": container}
    )
    if not post.get("id"):
        raise RuntimeError("Yayın belirsiz, elle doğrulayın")
    print("Instagram yayın kimliği", post["id"])
    link = meta_request(
        "GET", f"{API}/{post['id']}", token, params={"fields": "permalink"}
    )["permalink"]
    if urlparse(link).hostname in ("instagram.com", "www.instagram.com"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
            print(link, file=stream)
        print("::notice title=Reels::" + link)


def main():
    day = select(
        datetime.now(ZoneInfo("Europe/Istanbul")), os.environ["GITHUB_EVENT_NAME"]
    )
    mode = sys.argv[1]
    if mode == "day":
        print(day or "")
    elif (
        not day
        or day != os.environ["DAY"]
        or os.environ["GITHUB_REF"] != "refs/heads/main"
    ):
        raise RuntimeError("Tarih veya dal doğrulanamadı")
    elif mode == "upload":
        value = upload(Path("output/instagram_book.mp4"), day)
        if not value.isdigit():
            raise ValueError("Geçersiz medya kimliği")
        with open(os.environ["GITHUB_OUTPUT"], "a") as stream:
            print("container=" + value, file=stream)
    elif mode == "publish":
        publish(os.environ["CONTAINER"])


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print("::error title=Instagram::" + str(exc))
        raise SystemExit(1)
