"""Public, made-for-kids winter uploads. A reservation survives ambiguous responses."""

import hashlib, json, os, re, subprocess, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from reels import INTRO, metadata, select


def upload(day, file):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    now = datetime.now(ZoneInfo("Europe/Istanbul"))
    if (
        os.getenv("GITHUB_REF") != "refs/heads/main"
        or os.getenv("YOUTUBE_PUBLISH") != "true"
    ):
        raise RuntimeError("YouTube yayın izni yok")
    title, question = metadata(day)
    if day == INTRO:
        report = json.loads(file.with_name("render_report.json").read_text())
        if (
            file.name != "instagram_book.mp4"
            or report["title"] != title
            or report["status"] != "rendered"
            or report["sha256"] != hashlib.sha256(file.read_bytes()).hexdigest()
            or abs(report["video_duration"] - 68.708) > 0.1
        ):
            raise RuntimeError("Kitap sürümü doğrulanamadı")
        title += " | Resimli Masal Kitabı"
    elif (
        day != select(now, os.environ["GITHUB_EVENT_NAME"])
        or file.name != "masal_short.mp4"
    ):
        raise RuntimeError("Yayın tarihi veya dosyası uyuşmuyor")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            file,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    service = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "title": title + " | MinoMasal",
            "description": question + "\n\n#MinoMasal #ÇocukMasalları #Shorts",
            "categoryId": "1",
            "defaultAudioLanguage": "tr",
        },
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": True},
    }
    request = service.videos().insert(
        part="snippet,status",
        body=body,
        media_body=MediaFileUpload(
            str(file), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True
        ),
    )
    subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "POST",
            f"repos/{os.environ['GITHUB_REPOSITORY']}/git/refs",
            "-f",
            f"ref=refs/tags/minomasal-yt-winter-{day}",
            "-f",
            f"sha={os.environ['GITHUB_SHA']}",
            "--silent",
        ],
        check=True,
    )
    result = None
    while result is None:
        _, result = request.next_chunk()
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", result.get("id", "")):
        raise RuntimeError("Video kimliği belirsiz")
    link = "https://youtu.be/" + result["id"]
    status = result.get("status", {}).get("privacyStatus")
    print(f"::notice::YouTube {day} {status} {link}")
    if status != "public":
        raise RuntimeError("Herkese açık görünürlük doğrulanamadı")


if __name__ == "__main__":
    try:
        upload(sys.argv[1], Path(sys.argv[2]))
    except Exception as e:
        print(
            f"::error::YouTube kontrolü gerekli. {type(e).__name__} HTTP {getattr(e,'status_code',0)}"
        )
        raise SystemExit(1)
