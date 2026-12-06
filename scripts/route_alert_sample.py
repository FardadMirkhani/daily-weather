"""One-off: text Reza a SAMPLE of the winter-route bot's new alert layout (blank line between sections,
route-ahead weather by day), through the EZ Texting website, to one number only. Same layout code as the bot.
Live weather.gov forecast for the I-80 Mountain Zone (EB) towns ahead. The driver (and co-driver) are read from
Motive at run time by truck number, so no name is stored in this public repo or printed in the log."""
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


def motive(path, params=None):
    url = "https://api.gomotive.com" + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"X-Api-Key": os.environ["MOTIVE_API_KEY"], "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def label(d):
    import re
    if d.get("id") and not d.get("driver_company_id"):
        try:
            u = motive(f"/v1/users/{d['id']}"); d = {**d, **u.get("user", u)}
        except Exception:
            pass
    name = " ".join(filter(None, [d.get("first_name"), d.get("last_name")]))
    fid = str(d.get("driver_company_id") or "").strip()
    if not fid:
        m = re.fullmatch(r"(\d{7})[A-Za-z]?", str(d.get("username") or "")); fid = m.group(1) if m else ""
    return f"{name} (FedEx ID {fid})" if fid else name


def crew(truck):
    """(driver label, co-driver label) for the truck's current Motive driver; co-driver from today's/yesterday's log."""
    import datetime as dt
    veh = None
    for page in range(1, 20):
        items = [v.get("vehicle", v) for v in motive("/v1/vehicles", {"per_page": 100, "page_no": page}).get("vehicles", [])]
        veh = next((v for v in items if str(v.get("number")) == truck), None)
        if veh or len(items) < 100:
            break
    d = (veh or {}).get("current_driver") or {}
    if not d.get("id"):  # truck parked/no one logged in: use the Dec 2 driver, found by his driver ID
        for page in range(1, 20):
            users = [u.get("user", u) for u in motive("/v1/users", {"role": "driver", "per_page": 100, "page_no": page}).get("users", [])]
            d = next((u for u in users if str(u.get("driver_company_id")) == "5623199"), {})
            if d or len(users) < 100:
                break
    if not d.get("id"):
        sys.exit("No driver found in Motive; nothing sent.")
    if not d.get("first_name"):
        u = motive(f"/v1/users/{d['id']}"); d = u.get("user", u)
    co = []
    try:
        today = dt.date.today()
        logs = [l.get("log", l) for l in motive("/v1/logs", {"driver_ids[]": d["id"], "start_date": str(today - dt.timedelta(days=1)),
                                                               "end_date": str(today)}).get("logs", [])]
        for lg in sorted(logs, key=lambda l: l.get("date", ""), reverse=True)[:1]:
            co = [c.get("co_driver", c) for c in lg.get("co_drivers") or []]
    except Exception as e:
        print(f"co-driver lookup failed {type(e).__name__}")
    co = [c for c in co if c.get("id") != d["id"]]
    print(f"driver found: yes, co-drivers found: {len(co)}")
    return label(d), ", ".join(label(c) for c in co)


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


DRIVER_NOTICE = ("SAFETY NOTICE - Seaside Logistics: You just entered I-80 eastbound (Parleys / Echo / Wyoming). "
                 "Current conditions here: Winter Weather Advisory. Company policy prohibits driving this route in winter "
                 "when it is below 37F or in bad weather. Exit at the next safe exit and call dispatch before continuing.")
COLD_NOTICE = ("SAFETY - Seaside Logistics: If you are pulling Doubles with a dolly and the temperature drops below 37F at night, "
               "you must pull over and rest for the night, continue in the morning. Your risk of sliding and crashing due to "
               "black ice or poor traction is significantly high when pulling Doubles. Don't risk your life, it is not worth it. "
               "Sleep the night and continue in the morning.")


def main():
    driver, co = crew("529107")
    parts = ["TEST - managers' alert",
             "Route violation: Truck 529107\nDriver: " + driver + "\n" + (f"Co-driver: {co}\n" if co else "")
             + "Entered I-80 Mountain Zone (EB)\nTime: 10:28 PM PT, Dec 2\nHeading SE at 67 mph",
             "Conditions: Winter Weather Advisory\nDriver message sent: yes (Motive + text)"]
    ahead = by_day(outlook())
    if ahead:
        parts.append(ahead)
    team = "\n\n".join(parts)
    drv = "TEST - driver safety message\n\n" + DRIVER_NOTICE + "\n\n" + COLD_NOTICE
    print(f"sample: {len(team)} + {len(drv)} chars")
    if os.environ.get("SEND") != "yes":
        return
    # Same sending code as live alerts (route_alert.Api: EZ Texting API, banner on main).
    from route_alert import Api, restyle
    api = Api()
    for label, text in (("managers", team), ("driver", drv)):
        print(label, "sent by API, message id", api.send(restyle(text)[:1500], to=os.environ["TO_NUMBER"]))


if __name__ == "__main__":
    main()
