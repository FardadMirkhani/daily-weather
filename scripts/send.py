"""Send today's weather image + safety message via EZ Texting.

Env: EZ_USER, EZ_PASS (GitHub secrets), IMAGE_URL, and either TO_NUMBER (test) or GROUP_NAME.
"""
import json, os, sys, urllib.error, urllib.request
from roads import road_section
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://a.eztexting.com/v1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(name):
    path = os.path.join(ROOT, name)
    return open(path, encoding="utf-8").read().strip() if os.path.exists(path) else ""

SAFETY = read("safety-message.txt")
SUBJECT = read("subject-line.txt")  # shown in parentheses at the top; leave the file empty for none

def route_note(today):
    """Optional extra route detail for one day only: route-notes/YYYY-MM-DD.txt."""
    return read(os.path.join("route-notes", f"{today:%Y-%m-%d}.txt"))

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
    roads = road_section()
    note = route_note(today)
    head = f"{today:%a %b %-d, %Y}\n" + (roads + "\n\n" if roads else "") + (note + "\n\n" if note else "")
    text = head[:1500 - len(SAFETY)] + SAFETY  # the safety message is never cut off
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
    print(call("POST", "/messages", msg))

def main_twilio():
    import twilio_send
    today = datetime.now(ZoneInfo("America/New_York"))
    roads = road_section()
    # Carriers expect the registered brand name and opt-out wording in every text.
    text = "Seaside Logistics " + (SUBJECT + "\n" if SUBJECT else "\n") + f"{today:%a %b %-d, %Y}\n" + \
        (roads + "\n\n" if roads else "") + (route_note(today) + "\n\n" if route_note(today) else "") + SAFETY + "\n\nReply STOP to opt out."
    to = os.environ.get("TO_NUMBER")
    if to:
        twilio_send.send("TEST - " + text, os.environ["IMAGE_URL"], [("Test", twilio_send.e164(to))], "WEATHER TEST")
    else:
        twilio_send.send(text, os.environ["IMAGE_URL"], label="WEATHER")

if __name__ == "__main__":
    main()
