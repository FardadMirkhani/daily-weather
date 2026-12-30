"""Send today's weather image + safety message via EZ Texting.

Env: EZ_USER, EZ_PASS (GitHub secrets), IMAGE_URL, and either TO_NUMBER (test) or GROUP_NAME.
"""
import json, os, re, sys, urllib.error, urllib.request
from roads import road_section
from portland import portland_section
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://a.eztexting.com/v1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(name):
    path = os.path.join(ROOT, name)
    return open(path, encoding="utf-8").read().strip() if os.path.exists(path) else ""

SAFETY = read("safety-message.txt")
SUBJECT = read("subject-line.txt")  # shown in parentheses at the top; leave the file empty for none

MAX_TEXT = 1600

def temporary(lines):
    """Reza's words after a closure (Dec 30 2026): once, after the last one, to keep the text short."""
    last = max([i for i, l in enumerate(lines) if "CLOSED" in l], default=None)
    return [l + " - closures are typically temporary, check for updates" if i == last else l for i, l in enumerate(lines)]

def compose(today, with_portland=True, limit=MAX_TEXT):
    """Date, road alerts, Portland detail (while it is on) and the safety message, which is never cut off."""
    portland = ""
    if with_portland:
        try:
            portland = portland_section()
        except Exception as e:  # never block the daily send
            print("portland section failed:", e)
    note = os.environ.get("UPDATE_NOTE", "").strip()  # optional first line for a same-day corrected text
    roads = road_section()
    if portland:  # the Portland section covers I-5 in more detail
        roads = "\n".join(l for l in roads.split("\n") if not re.match(r"- (CA )?I-5 ", l))
        if "\n" not in roads:
            roads = ""
    # Reza's spacing: heading, blank line, bullets with no gaps, blank line before the next heading.
    lines = roads.replace("ROAD ALERTS:\n", "ROAD ALERTS\n\n").replace("\n- ", "\n\u2022 ").split("\n") if roads else []
    while True:
        text = "\n\n".join(x for x in (note, f"{today:%a %b %-d, %Y}\n\n" + "\n".join(temporary(lines)) if lines else f"{today:%a %b %-d, %Y}",
                                       portland, SAFETY) if x)
        if len(text) <= limit or not lines:
            break
        keep = [l for l in lines if not l.startswith("\u2022 +")]  # drop one alert and say there are more
        lines = keep[:-1] + ["\u2022 + more, call 511"] if len(keep) > 3 else []
    if len(text) > limit and portland:
        return compose(today, False)
    return text

_TOKEN = None

class WebFallback(Exception):
    pass

def token():
    """EZ Texting no longer accepts Basic auth here; trade the login for a short-lived access token."""
    global _TOKEN
    if _TOKEN is None:
        body = json.dumps({"appKey": os.environ["EZ_USER"], "appSecret": os.environ["EZ_PASS"]}).encode()
        req = urllib.request.Request(API + "/tokens/create", data=body, method="POST",
            headers={"Accept": "application/json", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                _TOKEN = json.loads(r.read())["accessToken"]
        except urllib.error.HTTPError as e:
            msg = f"EZ Texting login failed: {e.code} {e.read().decode()[:300]}"
            if os.environ.get("IMAGE_PATH"):
                print(msg + "\nAPI locked, sending through the EZ Texting website instead.")
                raise WebFallback()
            sys.exit(msg)
    return _TOKEN

def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + token(), "Accept": "application/json",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"EZ Texting {method} {path} failed: {e.code} {e.read().decode()[:300]}")

def main():
    tw = os.environ.get("TWILIO_ACCOUNT_SID") and os.environ.get("TWILIO_FROM") and \
        (os.environ.get("TWILIO_AUTH_TOKEN") or os.environ.get("TWILIO_API_SECRET"))
    if tw and os.environ.get("DRIVER_NUMBERS"):  # Twilio only once the driver list is in (i.e. after approval)
        return main_twilio()
    if not os.environ.get("EZ_USER") or not os.environ.get("EZ_PASS"):
        sys.exit("EZ_USER / EZ_PASS repository secrets are missing (Settings > Secrets and variables > Actions).")
    today = datetime.now(ZoneInfo("America/New_York"))
    text = compose(today)
    try:
        token()
    except WebFallback:
        import ez_web
        to = os.environ.get("TO_NUMBER")
        ez_web.send(("TEST - " + text) if to else text, os.environ["IMAGE_PATH"], SUBJECT,
                    to_number=to[-10:] if to else None, group=os.environ.get("GROUP_NAME", "Drivers"))
        return
    media = call("POST", "/media-files", {"mediaUrl": os.environ["IMAGE_URL"]})
    msg = {"message": text, "mediaFileId": media["id"], "messageType": "MMS"}
    if SUBJECT:
        msg["companyName"] = SUBJECT
    if os.environ.get("TO_NUMBER"):
        msg["toNumbers"] = [os.environ["TO_NUMBER"]]
        msg["message"] = "TEST - " + text
    else:
        name = os.environ.get("GROUP_NAME", "Drivers")
        groups = call("GET", "/contact-groups?page=0&size=100")["content"]
        ids = [g["id"] for g in groups if g["name"] == name]
        if not ids:
            sys.exit(f"Group {name!r} not found")
        msg["groupIds"] = ids
    prefix = "TEST - " if os.environ.get("TO_NUMBER") else ""
    # A 400-type refusal means nothing was sent, so try a shorter text, then the usual one without Portland.
    for shorter in (lambda: compose(today, limit=1490), lambda: compose(today, False), None):
        try:
            print(call("POST", "/messages", msg))
            return
        except SystemExit as e:
            if " failed: 4" not in str(e) or shorter is None:
                raise
            print(e, "\nRetrying with a shorter text.")
            msg["message"] = prefix + shorter()

def main_twilio():
    import twilio_send
    today = datetime.now(ZoneInfo("America/New_York"))
    # Carriers expect the registered brand name and opt-out wording in every text.
    text = "Seaside Logistics " + (SUBJECT + "\n" if SUBJECT else "\n") + \
        compose(today) + "\n\nReply STOP to opt out."
    to = os.environ.get("TO_NUMBER")
    if to:
        twilio_send.send("TEST - " + text, os.environ["IMAGE_URL"], [("Test", twilio_send.e164(to))], "WEATHER TEST")
    else:
        twilio_send.send(text, os.environ["IMAGE_URL"], label="WEATHER")

if __name__ == "__main__":
    main()
