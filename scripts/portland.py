"""Portland (I-5 north) detail for the daily text: what is ahead today and tonight, plus camera links.

Built fresh each morning from National Weather Service warnings and forecasts and Caltrans chain
controls. Runs only through LAST_DAY; after that the daily text goes back to normal by itself.
"""
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from roads import CHAIN_LABEL, UA, get

LAST_DAY = date(2027, 1, 3)
PT = ZoneInfo("America/Los_Angeles")
SEGMENTS = [  # label, points checked (the worst one counts)
    ("Grapevine", ["34.80,-118.88", "34.94,-118.93"]),
    ("Kettleman-Santa Nella", ["36.00,-119.96", "37.10,-121.02"]),
    ("Stockton-Redding", ["37.95,-121.29", "38.58,-121.49", "39.93,-122.18", "40.59,-122.39"]),
    ("Mt Shasta/Weed", ["41.31,-122.31", "41.42,-122.39"]),
    ("Siskiyou Summit", ["42.06,-122.60"]),
    ("Medford-Roseburg", ["42.33,-122.87", "42.75,-123.35", "43.22,-123.35"]),
    ("Eugene-Portland", ["44.05,-123.09", "44.94,-123.03", "45.52,-122.68"]),
]
CAMS = [
    ("Grapevine", "https://cwwp2.dot.ca.gov/vm/loc/d6/ker5atgrapevineuc.htm"),
    ("Redding", "https://cwwp2.dot.ca.gov/vm/loc/d2/fawndale.htm"),
    ("Mt Shasta", "https://cwwp2.dot.ca.gov/vm/loc/d2/centralmtshasta.htm"),
    ("Weed", "https://cwwp2.dot.ca.gov/vm/loc/d2/southweed.htm"),
    ("Oregon", "https://tripcheck.com/Pages/Mountain-Passes/siskiyou-summit"),
]
ALERTS = {  # NWS event -> short label, worst first
    "Blizzard Warning": "BLIZZARD", "Ice Storm Warning": "ICE STORM", "Winter Storm Warning": "WINTER STORM",
    "High Wind Warning": "HIGH WIND", "Flash Flood Warning": "FLASH FLOOD", "Flood Warning": "FLOODING",
    "Winter Storm Watch": "winter storm watch", "High Wind Watch": "high wind watch",
    "Winter Weather Advisory": "snow advisory", "Wind Advisory": "wind advisory",
    "Dense Fog Advisory": "dense fog", "Freezing Fog Advisory": "freezing fog", "Flood Watch": "flood watch",
}


def when(iso, now):
    t = datetime.fromisoformat(iso).astimezone(PT)
    clock = f"{t:%-I%p}"
    return clock if t.date() == now.date() else f"{t:%a} {clock}"


def alert_words(found, now):
    out = []
    for event in sorted(found, key=list(ALERTS).index)[:2]:
        start, end = found[event]
        span = ""
        if start and datetime.fromisoformat(start) > now:
            span = " " + when(start, now) + ("-" + when(end, now) if end else "")
        elif end:
            span = " til " + when(end, now)
        out.append(ALERTS[event] + span)
    return out


def snow_inches(text):
    """Largest new-snow amount in a forecast period, as (low, high) inches."""
    m = re.search(r"snow accumulation of (?:around )?(\w+)(?: to (\w+))? inch", text)
    if not m:
        return None
    words = {"one": 1, "two": 2, "three": 3}
    n = [words.get(x) or (int(x) if x.isdigit() else None) for x in m.groups() if x]
    return (n[0], n[-1]) if n and None not in n else None


def segment(points, now):
    found, temps, gusts, snows, texts = {}, [], [], [], []
    for p in points:
        for f in get("https://api.weather.gov/alerts/active?point=" + p)["features"]:
            a = f["properties"]
            if a["event"] in ALERTS:
                found.setdefault(a["event"], (a.get("onset"), a.get("ends") or a.get("expires")))
        url = get("https://api.weather.gov/points/" + p)["properties"]["forecast"]
        cutoff = now + timedelta(hours=24)
        ahead = [x for x in get(url)["properties"]["periods"] if datetime.fromisoformat(x["startTime"]) < cutoff
                 and datetime.fromisoformat(x["endTime"]) > now + timedelta(hours=2)]
        total = [0, 0]
        for x in ahead:
            d = x["detailedForecast"]
            temps.append(x["temperature"])
            gusts += [int(g) for g in re.findall(r"gusts as high as (\d+)", d)]
            s = snow_inches(d)
            if s:
                total = [total[0] + s[0], total[1] + s[1]]
            texts.append(d.lower())
        snows.append(total)
    bits = alert_words(found, now)
    low, high = max(snows, key=lambda s: s[1])
    alltext = " ".join(texts)
    if high:
        bits.append(f"snow {low}-{high} in" if low != high else f"snow {high} in")
    elif re.search(r"\bsnow\b", alltext):
        bits.append("rain/snow mix")
    elif "thunderstorm" in alltext:
        bits.append("rain, t-storms")
    elif "rain" in alltext:
        bits.append("rain")
    elif "fog" in alltext:
        bits.append("fog")
    else:
        bits.append("dry")
    if gusts and max(gusts) >= 25:
        bits.append(f"gusts {max(gusts)} mph")
    bits.append(f"{min(temps)}-{max(temps)}F")
    return ", ".join(bits)


def chains():
    worst = None
    for x in get("https://cwwp2.dot.ca.gov/data/d2/cc/ccStatusD02.json", {"User-Agent": UA["User-Agent"]})["data"]:
        c = x["cc"]
        st = c["statusData"]["status"]
        if c["location"]["route"] == "I-5" and (st in CHAIN_LABEL or st == "VS"):
            rank = {"VS": 0, "R-1": 1, "R-2": 2, "R-3": 3, "R-4": 4}[st]
            if worst is None or rank > worst[0]:
                worst = (rank, st, c["location"]["nearbyPlace"])
    if not worst:
        return ""
    return f"- Chains being checked near {worst[2]}" if worst[1] == "VS" else f"- I-5 near {worst[2]}: {CHAIN_LABEL[worst[1]]}"


def portland_section(now=None):
    now = now or datetime.now(PT)
    if now.date() > LAST_DAY:
        return ""
    lines = []
    for name, points in SEGMENTS:
        try:
            lines.append(f"- {name}: {segment(points, now)}")
        except Exception as e:  # never block the daily send
            print("portland source failed:", name, e)
    if not lines:
        return ""
    try:
        lines += [c for c in [chains()] if c]
    except Exception as e:
        print("chain source failed:", e)
    # Blank lines between areas and sections: these lines wrap on a phone and run together otherwise.
    return "PORTLAND TEAMS, I-5 NORTH\n\nWHAT IS AHEAD (next 24 hrs, Pacific):\n\n" + "\n\n".join(lines) + \
        "\n\nCall 511 for closures.\n\nCAMERAS:\n" + "\n".join(f"{n} {u}" for n, u in CAMS)


if __name__ == "__main__":
    s = portland_section()
    print(s, len(s), sep="\n")
