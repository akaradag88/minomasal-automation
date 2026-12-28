"""Istanbul publication window and independent trigger watchdog."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json, os, subprocess, sys, time

TZ = ZoneInfo("Europe/Istanbul")
FIRST = date(2026, 12, 21)
LAST = date(2027, 2, 28)


def window(now, early=False):
    day = now.date()
    # Leave 30 minutes within the hosted runner's six-hour limit.
    if (now.hour, now.minute) < ((12, 30) if early else (18, 0)):
        return None
    return day.isoformat() if FIRST <= day <= LAST else None


def gate(day):
    target = datetime.fromisoformat(day).replace(tzinfo=TZ, hour=18)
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


TIMER = "actions/workflows/winter-timer.yml"


def seed(now):
    tomorrow = now.date() + timedelta(days=1)
    if not (FIRST <= tomorrow <= LAST) or (now.hour, now.minute) < (19, 30):
        return
    runs = api(TIMER + "/runs?branch=main&per_page=30")["workflow_runs"]
    title = f"Winter timer {tomorrow}"
    if any(r["display_title"] == title and r["status"] != "completed" for r in runs):
        print(f"::notice::{tomorrow} sayacı zaten kurulu")
        return
    api(
        TIMER + "/dispatches",
        "--method",
        "POST",
        "-f",
        "ref=main",
        "-f",
        f"inputs[day]={tomorrow}",
    )
    print(f"::notice::{tomorrow} sayacı başlatıldı")


def timer(now, target):
    if target != now.date().isoformat() or not window(now, early=True):
        raise RuntimeError("Sayaç tarihi veya saati uygun değil")
    rescue()


def arm():
    now = datetime.now(TZ)
    if FIRST <= now.date() <= LAST and (now.hour, now.minute) >= (8, 45):
        when = now.replace(hour=14, minute=15, second=0, microsecond=0)
        if when > now:
            print(f"::notice::{now.date()} denetim 14.15 için hazır", flush=True)
            time.sleep((when - now).total_seconds())


def rescue():
    now = datetime.now(TZ)
    day = window(now, early=True)
    if not day:
        return
    # Every checkpoint uses fresh receipts. A delayed job checks immediately
    # and skips past times. Stop before crossing midnight.
    deadlines = [
        now.replace(hour=h, minute=m, second=0, microsecond=0)
        for h, m in [(17, 35), (18, 15), (19, 30)]
    ]
    for target in [now] + [
        t for t in deadlines if t > now and (t - now).total_seconds() <= 19800
    ]:
        current = datetime.now(TZ)
        if current < target:
            time.sleep((target - current).total_seconds())
            current = datetime.now(TZ)
        if window(current, early=True) != day:
            return
        try:
            watch(current)
        except subprocess.CalledProcessError:
            if target == deadlines[-1] or current >= deadlines[-1]:
                raise
            print(
                "::warning::GitHub denetimi başarısız, sonraki kontrolde tekrar denenecek"
            )


def watch(now):
    day = window(now, early=True)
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
    if sys.argv[1] == "seed":
        seed(now)
    if sys.argv[1] == "timer":
        timer(now, os.environ["TIMER_DAY"])
    if sys.argv[1] == "arm":
        arm()
    if sys.argv[1] == "rescue":
        rescue()
    if sys.argv[1] == "watch":
        watch(now)
    if sys.argv[1] == "day":
        print(window(now, early=True) or "")
    if sys.argv[1] == "gate":
        gate(os.environ["DAY"])
