"""Rewrite the winter-route bot's old one-paragraph managers' alert into the new layout (Dec 3 2026):
sections with blank lines, compass heading, driver ID instead of phone/login, weather ahead by day.
Used by route_alert.py until the new bot code is uploaded to AWS; text that isn't in the old format
(including alerts from the new code, driver warnings and 'Check needed' notes) passes through unchanged."""
import json, os, re, urllib.request

OLD = re.compile(
    r"^Route violation: Truck (?P<truck>.+?) - Driver: (?P<driver>.+?) - entered (?P<fence>.+?) at (?P<time>.+?)"
    r" heading (?P<bearing>\S+) deg at (?P<speed>\S+) mph\. Conditions: (?P<cond>.+?)\. "
    r"Driver message sent: (?P<sent>.+?)\.(?P<rest>.*)$", re.S)
HEADING_NOTE = " (heading unknown - truck slow/stopped)"
COLD_NOTE = " Cold-weather safety notice (doubles: stop for the night) also sent."


def compass(b):
    try:
        return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][round(float(b) % 360 / 45) % 8]
    except (TypeError, ValueError):
        return b


_users = None
def _motive_users():
    global _users
    if _users is None:
        _users = []
        key = os.environ.get("MOTIVE_API_KEY")
        if key:
            for page in range(1, 20):
                req = urllib.request.Request(f"https://api.gomotive.com/v1/users?role=driver&per_page=100&page_no={page}",
                                             headers={"X-Api-Key": key, "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    batch = [u.get("user", u) for u in json.loads(r.read()).get("users", [])]
                _users += batch
                if len(batch) < 100:
                    break
    return _users


def driver_id_label(label):
    """'Jorge Vazquez Garcia (5623199n)' or '(+1 760...)' -> 'Jorge Vazquez Garcia (ID 5623199)'; name only if no ID."""
    m = re.fullmatch(r"(.+?) \((.+)\)", label.strip())
    if not m:
        return label
    name, extra = m.groups()
    u = re.fullmatch(r"(\d{7})[A-Za-z]?", extra.strip())
    if u:
        return f"{name} (ID {u.group(1)})"
    digits = re.sub(r"\D", "", extra)[-10:]
    if len(digits) == 10:
        try:
            for usr in _motive_users():
                if re.sub(r"\D", "", usr.get("phone") or "")[-10:] == digits and usr.get("driver_company_id"):
                    return f"{name} (ID {usr['driver_company_id']})"
        except Exception as e:
            print(f"driver ID lookup failed: {type(e).__name__}")
    return name


def by_day(outlook):
    """'Town: Tonight 24F Partly Cloudy; Thursday 44F Mostly Sunny [ALERT] | Town: ...' -> day blocks."""
    towns, warned, days = [], [], []
    for seg in outlook.split(" | "):
        m = re.fullmatch(r"(.+?): (.*?)(?: \[(.+)\])?", seg.strip())
        if not m:
            return None
        town, pers, alerts = m.groups()
        if alerts:
            warned.append(f"{town}: {alerts}")
        rows = {}
        for p in pers.split("; "):
            pm = re.fullmatch(r"(.+?) (-?\d+[FC]) (.+)", p.strip())
            if not pm:
                return None
            rows[pm.group(1)] = f"{pm.group(2)} {pm.group(3)}"
            if pm.group(1) not in days:
                days.append(pm.group(1))
        towns.append((town, rows))
    blocks = ["ADVISORIES AHEAD:\n" + "\n".join(warned)] if warned else []
    for d in days:
        blocks.append(f"{d.upper()}:\n" + "\n".join(f"{t}: {r[d]}" for t, r in towns if d in r))
    return "\n\n".join(blocks)


def restyle(text):
    try:
        return _restyle(text)
    except Exception as e:  # never lose an alert over formatting
        print(f"restyle failed: {type(e).__name__}")
        return text


def _restyle(text):
    m = OLD.match(text)
    if not m:
        return text
    rest = m["rest"]
    unknown = rest.startswith(HEADING_NOTE)
    if unknown:
        rest = rest[len(HEADING_NOTE):]
    cold = rest.startswith(COLD_NOTE)
    if cold:
        rest = rest[len(COLD_NOTE):]
    rest = rest.strip()
    ahead = ""
    if rest:
        if not (rest.startswith("Next 24h ahead: ") and rest.endswith(".")):
            return text
        ahead = by_day(rest[len("Next 24h ahead: "):-1])
        if ahead is None:
            return text
    head = (f"Route violation: Truck {m['truck']}\nDriver: {driver_id_label(m['driver'])}\nEntered {m['fence']}\n"
            f"Time: {m['time']}\nHeading {compass(m['bearing'])} at {m['speed']} mph"
            + ("\n(heading unknown - truck slow/stopped)" if unknown else ""))
    status = f"Conditions: {m['cond']}\nDriver message sent: {m['sent']}"
    if cold:
        status += "\nCold-weather safety notice (doubles: stop for the night) also sent."
    return "\n\n".join(p for p in (head, status, ahead) if p)
