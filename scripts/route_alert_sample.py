"""One-off: text Reza a SAMPLE of the winter-route bot's new alert layout (blank line between sections,
route-ahead weather by day), through the EZ Texting website, to one number only. Same layout code as the bot.
Live weather.gov forecast for the I-80 Mountain Zone (EB) towns ahead. Driver name is a placeholder."""
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))

TOWNS = [("Evanston WY", 41.268, -110.963), ("Rock Springs WY", 41.587, -109.203),
         ("Rawlins WY", 41.791, -107.239), ("Laramie WY", 41.311, -105.591)]
KWS = ["winter storm", "blizzard", "ice storm", "winter weather", "freezing rain", "freezing fog",
       "lake effect snow", "snow squall", "extreme cold", "cold weather", "wind chill", "high wind"]


def nws(url, params=None):
    if not url.startswith("http"):
        url = "https://api.weather.gov" + url
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "seaside-winter-route-bot", "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def outlook():
    out = []
    for name, lat, lon in TOWNS:
        try:
            pt = nws(f"/points/{lat:.4f},{lon:.4f}")
            per = nws(pt["properties"]["forecast"])["properties"]["periods"][:2]
            t = {"town": name, "alerts": [], "periods": [
                {"name": x["name"], "temp": f"{x['temperature']}{x.get('temperatureUnit', 'F')}", "short": x["shortForecast"]} for x in per]}
            al = nws("/alerts/active", {"point": f"{lat:.4f},{lon:.4f}"})
            evs = sorted({(f.get("properties") or {}).get("event") or "" for f in al.get("features", [])})
            t["alerts"] = [e for e in evs if any(k in e.lower() for k in KWS)]
            out.append(t)
        except Exception as e:
            print(f"{name}: weather failed {type(e).__name__}")
    return out


def by_day(data):
    blocks = []
    warned = [t for t in data if t["alerts"]]
    if warned:
        blocks.append("ADVISORIES AHEAD:\n" + "\n".join(f"{t['town']}: " + ", ".join(t["alerts"]).upper() for t in warned))
    days = []
    for t in data:
        for x in t["periods"]:
            if x["name"] not in days:
                days.append(x["name"])
    for day in days:
        rows = [f"{t['town']}: {x['temp']} {x['short']}" for t in data for x in t["periods"] if x["name"] == day]
        blocks.append(f"{day.upper()}:\n" + "\n".join(rows))
    return "\n\n".join(blocks)


def main():
    parts = ["SAMPLE - new alert layout, not a real alert",
             "Route violation: Truck 529107\nDriver: (driver name)\nEntered I-80 Mountain Zone (EB)\n"
             "Time: 10:28 PM PT, Dec 2\nHeading 123 deg at 67 mph",
             "Conditions: Winter Weather Advisory\nDriver message sent: yes (Motive + text)"]
    ahead = by_day(outlook())
    if ahead:
        parts.append(ahead)
    text = "\n\n".join(parts)
    print(f"sample: {len(text)} chars")
    if os.environ.get("SEND") != "yes":
        print(text)
        return
    import ez_web
    from route_alert import banner
    banner("route-alert.png")
    ez_web.send(text[:1500], "route-alert.png", "Seaside Route Alert", to_number=os.environ["TO_NUMBER"][-10:])
    print("sample sent")


if __name__ == "__main__":
    main()
