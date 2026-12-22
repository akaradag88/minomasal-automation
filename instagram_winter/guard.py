"""Istanbul publication window and independent trigger watchdog."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json, os, subprocess, sys, time

TZ = ZoneInfo("Europe/Istanbul")
FIRST = date(2026, 12, 21)
LAST = date(2027, 2, 1)


def window(now, early=False):
    day = now.date()
    if now.hour < 6:
        day -= timedelta(days=1)
    elif now.hour < (18 if early else 19):
        return None
    return day.isoformat() if FIRST <= day <= LAST else None


def gate(day):
    target = datetime.fromisoformat(day).replace(tzinfo=TZ, hour=19)
    now = datetime.now(TZ)
    if window(now, early=True) != day:
        raise RuntimeError("Yayın aralığı dışında")
    time.sleep(max(0, (target - now).total_seconds()))
    if window(datetime.now(TZ)) != day:
        raise RuntimeError("Yayın günü değişti")


def api(path, *extra):
    result = subprocess.check_output(
        ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}", *extra],
        text=True,
    )
    return json.loads(result) if result.strip() else {}


def inspect(day, tags):
    missing = []
    unclear = []
    for platform, prefix in [
        ("youtube", "minomasal-yt-winter"),
        ("instagram", "minomasal-winter"),
    ]:
        if f"minomasal-sent-{platform}-{day}" in tags:
            continue
        if f"{prefix}-{day}" in tags:
            unclear.append(platform)
        else:
            missing.append(platform)
    return missing, unclear


def watch(now):
    day = window(now)
    if not day:
        print("Yayın aralığı dışında")
        return
    tags = {
        row["ref"].split("/")[-1] for row in api("git/matching-refs/tags/minomasal-")
    }
    missing, unclear = inspect(day, tags)
    workflow = "actions/workflows/instagram-winter.yml"
    runs = api(workflow + "/runs?branch=main&per_page=50")["workflow_runs"]
    relevant = [
        r
        for r in runs
        if window(
            datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")).astimezone(
                TZ
            ),
            early=True,
        )
        == day
    ]
    active = any(r["status"] != "completed" for r in relevant)
    print(
        f"::notice::{day} tetikleme={len(relevant)} çalışıyor={active} eksik={missing} belirsiz={unclear}"
    )
    if active:
        return
    if missing:
        api(
            workflow + "/dispatches",
            "--method",
            "POST",
            "-f",
            "ref=main",
            "-f",
            "inputs[preview]=false",
        )
        print("Eksik platformlar için yayın tetiklendi")
    if unclear:
        raise RuntimeError(
            "Yayın isteği var fakat sonuç belirsiz. Çift yüklemeyi önlemek için durdu: "
            + str(unclear)
        )


if __name__ == "__main__":
    now = datetime.now(TZ)
    if sys.argv[1] == "watch":
        watch(now)
    if sys.argv[1] == "day":
        print(window(now, early=os.getenv("GITHUB_EVENT_NAME") == "schedule") or "")
    if sys.argv[1] == "gate":
        gate(os.environ["DAY"])
