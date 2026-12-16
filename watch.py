"""CEnT-S Tashkent seat watcher for GitHub Actions.

Reads CISIA's public CEnT-S calendar and sends an ntfy push notification
when a session in Uzbekistan has free seats.
"""
import html
import os
import re
import sys
import urllib.request

CALENDAR_URL = "https://testcisia.it/calendario.php?tolc=cents&lingua=inglese"
COUNTRY = "UZBEKISTAN"
TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
TEST_MODE = os.environ.get("TEST_MODE", "false").lower() == "true"

CLOSED = re.compile(r"NOT LONGER AVAILABLE|CLOSED|ESAURIT|CHIUS|NON PIU", re.I)
OPEN = re.compile(r"AVAILABLE|DISPONIBIL", re.I)


def notify(title, message, priority="urgent"):
    if not TOPIC:
        print("NTFY_TOPIC secret is missing; cannot notify.")
        return
    req = urllib.request.Request(
        f"https://ntfy.sh/{TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": priority, "Tags": "rotating_light"},
        method="POST",
    )
    urllib.request.urlopen(req, timeout=20).read()
    print("Notification sent:", title)


def clean(cell):
    text = re.sub(r"<[^>]+>", " ", cell)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def uzbek_rows():
    req = urllib.request.Request(CALENDAR_URL, headers={"User-Agent": "Mozilla/5.0"})
    page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    rows = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page):
        cells = [clean(c) for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", tr)]
        if len(cells) >= 8 and COUNTRY in cells[2].upper():
            rows.append({
                "university": cells[1], "city": cells[3], "deadline": cells[4],
                "seats": cells[5], "state": cells[6], "date": cells[7],
            })
    return rows


def is_open(row):
    if CLOSED.search(row["state"]):
        return False
    digits = re.sub(r"[^0-9]", "", row["seats"])
    if digits:
        return int(digits) > 0
    return bool(OPEN.search(row["state"]))


def main():
    if TEST_MODE:
        notify("CEnT-S GitHub takibi calisiyor",
               "Bu bir deneme. Taskent'te yer acilinca buraya acil bildirim gelecek.",
               "default")
    rows = uzbek_rows()
    if not rows:
        print("No Uzbekistan session in the calendar.")
    for r in rows:
        state = "OPEN" if is_open(r) else "full/closed"
        print(f"{r['city']} {r['date']} seats={r['seats']} state={r['state']} -> {state}")
        if is_open(r):
            notify(
                "CEnT-S TASKENT: YER ACILDI!",
                f"{r['university']} - {r['city']}, sinav {r['date']}, "
                f"son rezervasyon {r['deadline']}, bos koltuk: {r['seats']}. "
                "Hemen rezervasyon yap ya da Claude'a 'yer acildi' yaz!",
            )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # keep the scheduled job green on temporary site errors
        print("Check failed:", exc)
        sys.exit(0)
