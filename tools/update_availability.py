"""Build availability.json for the public calendar.

Reads only chalet + check-in/check-out dates from the booking app's database
(never names, phones, ID numbers or prices) and writes the booked nights per
chalet. The night of check_out itself is free, so a new guest can check in the
day the previous one leaves.

Needs the SUPABASE_KEY secret in the repo (Settings > Secrets and variables > Actions).
"""
import datetime as dt
import json
import os
import urllib.parse
import urllib.request

URL = "https://jcvkigxjzazxztfaniff.supabase.co/rest/v1/bookings"
KEY = os.environ["SUPABASE_KEY"]
CHALETS = ["شاليه ١", "شاليه ٢"]
OUT = os.path.join(os.path.dirname(__file__), "..", "availability.json")

today = dt.date.today()
query = urllib.parse.urlencode({
    "select": "chalet,check_in,check_out",
    "check_out": f"gt.{today.isoformat()}",
})
req = urllib.request.Request(f"{URL}?{query}", headers={"apikey": KEY, "Authorization": f"Bearer {KEY}"})
with urllib.request.urlopen(req, timeout=30) as r:
    rows = json.load(r)

booked = {c: set() for c in CHALETS}
for row in rows:
    c = row.get("chalet")
    if c not in booked or not row.get("check_in") or not row.get("check_out"):
        continue
    start = dt.date.fromisoformat(str(row["check_in"])[:10])
    end = dt.date.fromisoformat(str(row["check_out"])[:10])
    if end <= start:  # same-day (no overnight) booking still takes the day
        end = start + dt.timedelta(days=1)
    d = max(start, today)
    while d < end:
        booked[c].add(d.isoformat())
        d += dt.timedelta(days=1)

new = {c: sorted(v) for c, v in booked.items()}
try:
    with open(OUT, encoding="utf-8") as fh:
        old = json.load(fh).get("booked")
except (OSError, ValueError):
    old = None

if old != new:  # commit only when bookings changed, not every run
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "booked": new},
                  fh, ensure_ascii=False, indent=1)
    print("availability.json updated:", {c: len(v) for c, v in new.items()})
else:
    print("no change")
