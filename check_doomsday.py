"""
Avengers: Doomsday ticket watcher for Blockbuster Cinemas BD.
Runs on GitHub Actions; checks every 2 minutes.
When the film appears, it sends a Telegram message and rings your
Telegram with a voice call (via CallMeBot), then stops alerting.
"""

import os
import re
import sys
import time
import urllib.parse
import urllib.request

PAGES = [
    "https://blockbusterbd.com/",
    "https://blockbusterbd.com/Movies",
    "https://blockbusterbd.com/Movies/Upcoming",
    "https://blockbusterbd.com/Schedule",
]

# "Avengers End game encore" is a different film, so we only look for "doomsday".
PATTERN = re.compile(r"dooms\s*day", re.IGNORECASE)
DONE_FILE = "found.txt"

TG_USER = os.environ.get("TELEGRAM_USERNAME", "").strip()
if TG_USER and not TG_USER.startswith("@"):
    TG_USER = "@" + TG_USER


def fetch(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="ignore")


def callmebot(endpoint, params):
    url = f"https://api.callmebot.com/{endpoint}?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            print(f"CallMeBot {endpoint}: HTTP {r.status}")
    except Exception as e:
        print(f"CallMeBot {endpoint} failed: {e}")


def alert(text):
    if not TG_USER:
        print("TELEGRAM_USERNAME secret is missing, cannot alert.")
        return
    # 1) Telegram text message
    callmebot("text.php", {"user": TG_USER, "text": text})
    # 2) Telegram voice call (rings your phone), repeats the message 3 times
    callmebot(
        "start.php",
        {
            "user": TG_USER,
            "text": "Avengers Doomsday tickets are on Blockbuster. Wake up and book now.",
            "lang": "en-US-Standard-B",
            "rpt": "3",
        },
    )


def find_film():
    for page in PAGES:
        try:
            html = fetch(page)
        except Exception as e:
            print(f"Could not open {page}: {e}")
            continue
        m = PATTERN.search(html)
        if not m:
            print(f"Not on {page}")
            continue
        # Look for the film's Details link close to where the name appears
        window = html[max(0, m.start() - 3000): m.end() + 3000]
        ids = re.findall(r"/Movies/Details/(\d{4,6})", window)
        link = f"https://blockbusterbd.com/Movies/Details/{ids[0]}" if ids else page
        booking_open = bool(re.search(r"/Booking/", window))
        return link, booking_open
    return None


def main():
    if os.environ.get("TEST_ALERT") == "true":
        alert("Test: your Doomsday ticket bot is working.")
        return

    if os.path.exists(DONE_FILE):
        print("Already alerted before. Delete found.txt to re-arm.")
        return

    # GitHub only starts a run every 5 minutes at most, so each run
    # checks 3 times, 2 minutes apart (at 0, 2 and 4 minutes).
    result = None
    for i in range(3):
        if i > 0:
            time.sleep(120)
        result = find_film()
        if result:
            break
        print(f"Check {i + 1}: not listed yet.")
    if not result:
        return

    link, booking_open = result
    status = "Booking looks OPEN" if booking_open else "Listed, booking may not be open yet"
    alert(f"🎬 Avengers: Doomsday is on Blockbuster BD!\n{status}.\n{link}")

    with open(DONE_FILE, "w") as f:
        f.write(link + "\n")
    print("Alert sent. found.txt created.")


if __name__ == "__main__":
    sys.exit(main())
