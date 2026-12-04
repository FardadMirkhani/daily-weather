"""Weekly shop arrival report (Reza, Dec 4 2026).

Trucks arriving at the three repair-shop geofences in Motive (Jack's Diesel, Ryder, TDR) are listed with
arrival time and every driver in the truck (driver on the ELD at entry plus any co-driver on that day's
HOS log), so next week's schedule can be planned. Runs Saturdays; covers the 7 days before (Sat-Fri, Pacific).

Source: Motive GET /v1/geofences/events (start_time = entry, start_driver = driver logged in at entry).
MODE=check   prints only counts and geofence setup (safe for the public Actions log), writes nothing.
MODE=report  also writes out/shop-arrivals-<date>.xlsx (names and IDs never go to the log).
"""
import datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

KEY = os.environ["MOTIVE_API_KEY"]
MODE = os.environ.get("MODE", "check")
PT = ZoneInfo("America/Los_Angeles")
SHOPS = {  # report label -> lowercase name fragments that identify the Motive geofence
    "Jack's Diesel Repair": ["jack"],
    "Ryder": ["ryder", "rider"],
    "TDR": ["tdr"],
}
OUT = "out"


def call(path, params=None):
    q = ("?" + urllib.parse.urlencode(params, doseq=True)) if params else ""
    req = urllib.request.Request("https://api.gomotive.com" + path + q,
                                 headers={"X-Api-Key": KEY, "Accept": "application/json"})
    for attempt in range(4):
        try:
            return json.load(urllib.request.urlopen(req, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(5 * (attempt + 1)); continue
            print(f"Motive {path}: HTTP {e.code}"); return {}


def pages(path, key, params=None, per=100):
    out, page = [], 1
    while True:
        d = call(path, {**(params or {}), "per_page": per, "page_no": page})
        batch = d.get(key, d if isinstance(d, list) else [])
        out += batch
        if len(batch) < per or page >= 50:
            return out
        page += 1


def shop_of(name):
    n = (name or "").lower()
    for label, frags in SHOPS.items():
        if any(re.search(r"\b" + f, n) for f in frags):
            return label
    return None


def fedex_id(d):
    """FedEx driver ID = Motive 'driver company ID', else the 7 digits of a '5623199n'-style username."""
    cid = str(d.get("driver_company_id") or "").strip()
    if cid:
        return cid
    m = re.fullmatch(r"(\d{7})[A-Za-z]?", str(d.get("username") or ""))
    return m.group(1) if m else ""


def name(d):
    return " ".join(filter(None, [d.get("first_name"), d.get("last_name")])).strip()


_users = {}
def profile(d):
    """Event/log driver records can be thin: fill name and company ID from the user profile."""
    if not d or not d.get("id"):
        return d or {}
    if d.get("first_name") and d.get("driver_company_id"):
        return d
    if d["id"] not in _users:
        u = call(f"/v1/users/{d['id']}")
        _users[d["id"]] = u.get("user", u) if isinstance(u, dict) else {}
    return {**d, **{k: v for k, v in _users[d["id"]].items() if v not in (None, "")}}


_logs = {}
def co_drivers(driver_id, day):
    """Co-drivers on the driver's HOS log for that day (team trucks)."""
    k = (driver_id, day)
    if k not in _logs:
        d = call("/v1/logs", {"driver_ids[]": driver_id, "start_date": day, "end_date": day, "per_page": 5})
        found = []
        for lg in d.get("logs", []):
            for c in (lg.get("log", lg).get("co_drivers") or []):
                c = c.get("co_driver", c)
                if c.get("id") and c["id"] != driver_id and c["id"] not in [x["id"] for x in found]:
                    found.append(c)
        _logs[k] = found
    return _logs[k]


def main():
    today = dt.datetime.now(PT).date()
    end = today - dt.timedelta(days=(today.weekday() - 4) % 7)   # most recent Friday (today if Friday)
    if os.environ.get("END_DATE"):
        end = dt.date.fromisoformat(os.environ["END_DATE"])
    start = end - dt.timedelta(days=6)                               # Saturday before
    print(f"Period: {start} (Sat) to {end} (Fri), Pacific time")

    fences = [g.get("geofence", g) for g in pages("/v1/geofences", "geofences")]
    print("Geofences in Motive:", len(fences))
    shops = {}
    for g in fences:
        s = shop_of(g.get("name"))
        if s:
            shops[g["id"]] = s
            keys = sorted(k for k in g if k not in ("coordinates", "points", "polygon", "geometry"))
            print(f"  match for {s}: '{g.get('name')}' id={g['id']} type={g.get('type') or g.get('shape')} "
                  f"status={g.get('status', g.get('active'))} fields={keys}")
    for s in SHOPS:
        if s not in shops.values():
            print(f"  NO geofence found for {s}")
    if not shops:
        sys.exit(1)

    # A day either side, then filter by Pacific arrival time.
    evs = pages("/v1/geofences/events", "geofence_events",
                {"start_date": (start - dt.timedelta(days=1)).isoformat(),
                 "end_date": (end + dt.timedelta(days=1)).isoformat(),
                 "geofence_ids[]": list(shops)})
    evs = [e.get("geofence_event", e) for e in evs]
    rows = []
    stats = {s: {"arrivals": 0, "no_driver": 0, "no_id": 0, "team": 0} for s in SHOPS}
    for e in evs:
        if e.get("geofence_id") not in shops or not e.get("start_time"):
            continue
        t = dt.datetime.fromisoformat(e["start_time"].replace("Z", "+00:00")).astimezone(PT)
        if not (start <= t.date() <= end):
            continue
        shop, st = shops[e["geofence_id"]], stats[shops[e["geofence_id"]]]
        st["arrivals"] += 1
        drv = e.get("start_driver") or e.get("end_driver") or {}
        crew = []
        if drv.get("id"):
            crew = [profile(drv)] + [profile(c) for c in co_drivers(drv["id"], t.date().isoformat())]
        else:
            st["no_driver"] += 1
        if len(crew) > 1:
            st["team"] += 1
        veh = e.get("vehicle") or {}
        left = e.get("end_time")
        left = dt.datetime.fromisoformat(left.replace("Z", "+00:00")).astimezone(PT) if left else None
        for i, d in enumerate(crew or [{}]):
            if d and not fedex_id(d):
                st["no_id"] += 1
            rows.append({"Driver Name": name(d) if d else "NO DRIVER LOGGED IN",
                         "FedEx ID": fedex_id(d) if d else "",
                         "Arrival Date": t.date(), "Arrival Time (PT)": t.strftime("%H:%M"),
                         "Location": shop, "Truck": veh.get("number") or "",
                         "Role": ("Driver" if i == 0 else "Co-driver") if d else "",
                         "Departed (PT)": left.strftime("%Y-%m-%d %H:%M") if left else "still there",
                         "_t": t})
    print("Events returned by Motive:", len(evs))
    for s, st in stats.items():
        print(f"  {s}: {st['arrivals']} arrivals, {st['team']} team trucks, "
              f"{st['no_driver']} with no driver logged in, {st['no_id']} drivers missing a FedEx ID")
    print("Report rows (one per driver):", len(rows))

    if MODE != "report":
        return
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    os.makedirs(OUT, exist_ok=True)
    rows.sort(key=lambda r: (r["_t"], r["Location"], r["Role"] != "Driver"))
    cols = ["Driver Name", "FedEx ID", "Arrival Date", "Arrival Time (PT)", "Location", "Truck", "Role", "Departed (PT)"]
    wb = Workbook(); ws = wb.active; ws.title = "Arrivals"
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append([r[c] for c in cols])
    for row in ws.iter_rows(min_row=2, min_col=3, max_col=3):
        row[0].number_format = "yyyy-mm-dd"
    for i, w in enumerate([24, 11, 12, 16, 20, 9, 10, 18], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    path = f"{OUT}/shop-arrivals-{start}-to-{end}.xlsx"
    wb.save(path)
    print("Wrote", os.path.basename(path))
    send_email(path, start, end, stats)


def send_email(path, start, end, stats):
    """Gmail SMTP with an app password. Secrets: SMTP_USER, SMTP_PASS, REPORT_TO (comma-separated)."""
    import smtplib
    from email.message import EmailMessage
    user, pw = os.environ.get("SMTP_USER", "").strip(), os.environ.get("SMTP_PASS", "").replace(" ", "").strip()
    to = [a.strip() for a in os.environ.get("REPORT_TO", "").replace(";", ",").split(",") if a.strip()]
    if not (user and pw and to):
        print("Email not sent: SMTP_USER, SMTP_PASS or REPORT_TO secret is missing"); sys.exit(1)
    msg = EmailMessage()
    msg["Subject"] = f"Shop arrivals {start:%b %-d} - {end:%b %-d}"
    msg["From"], msg["To"] = user, ", ".join(to)
    lines = [f"{s}: {st['arrivals']} truck arrivals" for s, st in stats.items()]
    msg.set_content("Trucks that arrived at the shops last week, one row per driver (team drivers both listed).\n\n"
                    + "\n".join(lines) + "\n\nTimes are Pacific. Source: Motive geofences.\n")
    with open(path, "rb") as f:
        msg.add_attachment(f.read(), maintype="application",
                           subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           filename=os.path.basename(path))
    with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"), 465, timeout=60) as smtp:
        smtp.login(user, pw)
        smtp.send_message(msg)
    print(f"Emailed to {len(to)} recipient(s)")


if __name__ == "__main__":
    main()
