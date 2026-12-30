"""Portland (I-5 north) detail for the daily text: what is ahead today and tonight, plus camera links.

Built fresh each morning from National Weather Service warnings and forecasts and Caltrans chain
controls and closures. Runs only through LAST_DAY; after that the daily text goes back to normal by itself.
"""
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import closures
from roads import CHAIN_LABEL, UA, get

LAST_DAY = date(2027, 1, 3)
MAX_SECTION = 1130  # leaves room in the 1,600-character text for the road alerts and safety message
PT = ZoneInfo("America/Los_Angeles")
SEGMENTS = [  # label, points checked (the worst one counts)
    ("Grapevine", ["34.80,-118.88", "34.94,-118.93"]),
    ("Kettleman City to Santa Nella", ["36.00,-119.96", "37.10,-121.02"]),
    ("Stockton to Redding", ["37.95,-121.29", "38.58,-121.49", "39.93,-122.18", "40.59,-122.39"]),
    ("Mt. Shasta and Weed", ["41.31,-122.31", "41.42,-122.39"]),
    ("Siskiyou Summit", ["42.06,-122.60"]),
    ("Medford to Roseburg", ["42.33,-122.87", "42.75,-123.35", "43.22,-123.35"]),
    ("Eugene to Portland", ["44.05,-123.09", "44.94,-123.03", "45.52,-122.68"]),
]
VALLEY = ["Kettleman City to Santa Nella", "Stockton to Redding"]
CAMS = [
    ("Grapevine", "https://cwwp2.dot.ca.gov/vm/loc/d6/ker5atgrapevineuc.htm"),
    ("Redding", "https://cwwp2.dot.ca.gov/vm/loc/d2/fawndale.htm"),
    ("Mt. Shasta", "https://cwwp2.dot.ca.gov/vm/loc/d2/centralmtshasta.htm"),
    ("Siskiyou Summit", "https://tripcheck.com/Pages/Mountain-Passes/siskiyou-summit"),
]
WIND = ["High Wind Warning", "High Wind Watch", "Wind Advisory"]
SNOW = ["Blizzard Warning", "Ice Storm Warning", "Winter Storm Warning", "Winter Storm Watch", "Winter Weather Advisory"]
FLOOD = ["Flash Flood Warning", "Flood Warning", "Flood Watch"]
FOG = ["Dense Fog Advisory", "Freezing Fog Advisory"]
WARNED = {"Blizzard Warning", "Ice Storm Warning", "Winter Storm Warning"}


def when(iso, now):
    t = datetime.fromisoformat(iso).astimezone(PT)
    return f"{t:%a} {t:%-I%p}"


def span(a, now):
    start, end = a.get("onset"), a.get("ends") or a.get("expires")
    if start and datetime.fromisoformat(start) > now:
        if not end:
            return when(start, now) + " on"
        first, last = when(start, now), when(end, now)
        return f"{first} to {last.split()[1] if last.split()[0] == first.split()[0] else last}"
    return "until " + when(end, now) if end else "now"


def worst(alerts, names):
    hits = [a for a in alerts if a["event"] in names]
    return min(hits, key=lambda a: names.index(a["event"])) if hits else None


def alert_gust(a):
    text = " ".join(a["description"].split())
    n = [int(x) for m in re.findall(r"gust(?:s|ing)?(?: as high as| up to| of| to)? (\d+)(?: to (\d+))? mph", text) for x in m if x]
    return max(n) if n else 0


def alert_snow(a):
    """Largest total in the warning text, such as '2 to 4 feet of snow'."""
    text = " ".join(a["description"].split())
    road = re.search(r"(\w+) to (\w+) (inches|feet) of snow on (?:I-5|Interstate 5)", text)  # the highway's own total wins
    if road:
        return f"{road[1].replace('One', '1')} to {road[2]} {road[3]} of snow"
    best = None
    for lo, hi, unit in re.findall(r"accumulations? (?:of |between |up to )?(\d+)(?: (?:to|and) (\d+))? (inch|feet|foot)", text):
        size = int(hi or lo) * (1 if unit == "inch" else 12)
        if best is None or size > best[0]:
            best = (size, (f"{lo} to {hi}" if hi else f"Up to {lo}") + (" inches" if unit == "inch" else " feet") + " of snow")
    return best[1] if best else "Snow"


def snow_inches(text):
    """New snow in one forecast period, as (low, high) inches."""
    m = re.search(r"snow accumulation of (?:around )?(\w+)(?: to (\w+))? inch", text)
    if not m:
        return None
    words = {"one": 1, "two": 2, "three": 3}
    n = [words.get(x) or (int(x) if x.isdigit() else None) for x in m.groups() if x]
    return (n[0], n[-1]) if n and None not in n else None


def segment(points, now, rollover=False):
    """Plain sentences for one stretch, its flooding note, and whether a winter storm warning covers it."""
    alerts, temps, gusts, snows, texts = [], [], [], [], []
    for p in points:
        alerts += [f["properties"] for f in get("https://api.weather.gov/alerts/active?point=" + p)["features"]]
        url = get("https://api.weather.gov/points/" + p)["properties"]["forecast"]
        cutoff = now + timedelta(hours=24)
        total = [0, 0]
        for x in get(url)["properties"]["periods"]:
            if datetime.fromisoformat(x["startTime"]) >= cutoff or datetime.fromisoformat(x["endTime"]) <= now + timedelta(hours=2):
                continue
            d = x["detailedForecast"]
            temps.append(x["temperature"])
            gusts += [int(g) for g in re.findall(r"gusts as high as (\d+)", d)]
            s = snow_inches(d)
            if s:
                total = [total[0] + s[0], total[1] + s[1]]
            texts.append(d.lower())
        snows.append(total)
    text = " ".join(texts)
    out = []
    snow, wind, flood, fog = (worst(alerts, k) for k in (SNOW, WIND, FLOOD, FOG))
    low, high = max(snows, key=lambda s: s[1])
    if snow:
        ice = snow["event"] == "Ice Storm Warning"
        out.append(("ICE STORM" if ice else alert_snow(snow)) + (" possible" if "Watch" in snow["event"] else "") + f", {span(snow, now)}.")
    elif high:
        out.append(f"{low} to {high} inches of snow today." if low != high else f"About {high} in of snow today.")
    elif re.search(r"\bsnow\b", text):
        out.append("Rain and snow mix.")
    gust = max([alert_gust(wind) if wind else 0] + gusts)
    if wind:
        out.append(f"Gusts to {gust} mph" + (" possible" if "Watch" in wind["event"] else "") + f", {span(wind, now)}.")
    elif gust >= 30:
        out.append(f"Gusts to {gust} mph.")
    if rollover and wind and gust >= 50:
        out.append("Strong crosswinds, use care with doubles.")
    water = (("FLOODING" if "Warning" in flood["event"] else "Flooding possible") + f", {span(flood, now)}.") if flood else ""
    if fog:
        out.append(("Freezing" if "Freezing" in fog["event"] else "Dense") + " fog.")
    if not out and not water:
        out.append("Rain." if "rain" in text else "Dry.")
    if snow and snow["event"] in WARNED:
        out.append("Closures possible.")
    if temps:
        out.append(f"{min(temps)}-{max(temps)}F.")
    return " ".join(out), water, bool(snow and snow["event"] in WARNED)


def chains():
    """I-5 chain controls in force between Redding and Oregon, for example 'CHAINS REQUIRED near Weed'."""
    spots = {}
    for x in get("https://cwwp2.dot.ca.gov/data/d2/cc/ccStatusD02.json", {"User-Agent": UA["User-Agent"]})["data"]:
        c = x["cc"]
        st, place = c["statusData"]["status"], c["location"]["nearbyPlace"]
        if c["location"]["route"] == "I-5" and (st in CHAIN_LABEL or st == "VS") and place not in spots.get(st, []):
            spots.setdefault(st, []).append(place)
    words = [f"{CHAIN_LABEL[st]} near " + ", ".join(spots[st]) for st in ("R-4", "R-3", "R-2", "R-1") if st in spots]
    if "VS" in spots:
        words.append("must have chains to pass " + ", ".join(spots["VS"]))
    return "; ".join(words) + "." if words else "None required right now on I-5 in N. California."


def portland_section(now=None):
    now = now or datetime.now(PT)
    if now.date() > LAST_DAY:
        return ""
    lines, valley = [], []
    for name, points in SEGMENTS:
        try:
            words, water, _ = segment(points, now, rollover=name.startswith("Stockton"))
            if name in VALLEY and water:  # one flooding line for the whole valley
                valley.append(water)
                water, words = "", words or "See Central Valley."
            lines.append(f"\u2022 {name}: " + " ".join(x for x in (words, water) if x))
            if name == VALLEY[-1] and valley:
                lines.append("\u2022 Central Valley: " + " ".join(dict.fromkeys(valley)))
        except Exception as e:  # never block the daily send
            print("portland source failed:", name, e)
    if not lines:
        return ""
    try:
        chain = chains()
    except Exception as e:
        print("chain source failed:", e)
        chain = ""
    # Conditions only. Never tell drivers to wait, stay put, turn back or call dispatch (Reza, Dec 29 2026).
    shut = closures.portland()  # trucks turned back or traffic held right now comes first
    if any(x.startswith("CLOSED") for x in shut):
        lines = [x.replace(" Closures possible.", "") for x in lines]

    def build():
        parts = ["ROAD CONDITIONS: SOCAL TO PORTLAND (I-5 NORTH)",
                 "WHAT IS AHEAD", "\n".join(["\u2022 " + x for x in shut] + lines),
                 "LIVE CAMERAS", "\n".join(f"\u2022 {n}: {u}" for n, u in CAMS),
                 "CHAINS", "\n".join("\u2022 " + x for x in (chain, "Carry chains. Road info: 511.") if x),
                 "Proceed with caution. Use your judgment."]
        return "\n\n".join(parts)

    # Too long: drop the least important words first (the doubles note is in the safety message too).
    for old in (r" Strong crosswinds, use care with doubles\.", r" (?:[4-9]\d|1\d\d)-\d+F\.$", r"^\u2022 [^:]+: (?:Rain|Dry)\.(?: \d+-\d+F\.)?$", r" \d+-\d+F\.$"):
        if len(build()) <= MAX_SECTION:
            break
        lines = [x for x in (re.sub(old, "", x) for x in lines) if x]
    return build()


if __name__ == "__main__":
    s = portland_section()
    print(s, len(s), sep="\n")
