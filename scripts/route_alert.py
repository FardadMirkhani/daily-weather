"""Send the winter-route bot's alert texts through the EZ Texting API (the website as a fallback).

The bot (AWS Lambda) starts the "Route alert text" workflow with one sealed PAYLOAD: encrypted and
signed with a key derived from the EZ Texting password, because this repo and its run inputs are public.
Inside: {"sends": [{"to": "8581234567", "text": ...} | {"group": "management", "text": ...}]}.
Nothing private (numbers, names, message text) is printed.
"""
import base64, hashlib, hmac, json, os, sys, zlib

sys.path.insert(0, os.path.dirname(__file__))
import ez_web
from alert_format import restyle


def unseal(payload, password):
    key = hashlib.sha256(b"seaside-route-alert|" + password.strip().encode()).digest()
    raw = base64.urlsafe_b64decode(payload.strip())
    nonce, tag, ct = raw[:16], raw[16:32], raw[32:]
    if not hmac.compare_digest(tag, hmac.new(key, nonce + ct, hashlib.sha256).digest()[:16]):
        sys.exit("Payload check failed: the key in AWS (EZ_PASSWORD or ALERT_KEY) does not match this repo's secret.")
    stream = b"".join(hashlib.sha256(key + nonce + i.to_bytes(4, "big")).digest() for i in range(len(ct) // 32 + 1))
    return json.loads(zlib.decompress(bytes(x ^ y for x, y in zip(ct, stream))))


def banner(path):
    """Small 'ROUTE ALERT' picture: the website send flow is the proven MMS one, which allows long texts."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (600, 200), (190, 20, 20))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("DejaVuSans-Bold.ttf", 56)
    except Exception:
        f = ImageFont.load_default()
    d.text((300, 100), "ROUTE ALERT", fill="white", font=f, anchor="mm")
    img.save(path)


BANNER_URL = "https://raw.githubusercontent.com/FardadMirkhani/daily-weather/main/images/route-alert-banner.png"


class Api:
    """EZ Texting API (same calls as the daily weather text in send.py). Any error raises, so the caller
    can fall back to the website for that text."""
    def __init__(self):
        import send
        self.call = send.call
        self.media = None
        self.groups = None

    def _call(self, method, path, body=None):
        try:
            return self.call(method, path, body)
        except SystemExit as e:  # send.call exits on HTTP errors
            raise RuntimeError(str(e)[:80].split(":")[0])

    def send(self, text, to=None, group=None):
        if self.media is None:
            self.media = self._call("POST", "/media-files", {"mediaUrl": BANNER_URL})["id"]
        msg = {"message": text, "mediaFileId": self.media, "messageType": "MMS", "companyName": "Seaside Route Alert"}
        if to:
            msg["toNumbers"] = [to[-10:]]
        else:
            if self.groups is None:
                self.groups = {g["name"].strip().lower(): g["id"]
                               for g in self._call("GET", "/contact-groups?page=0&size=100")["content"]}
            gid = self.groups.get((group or "management").strip().lower())
            if not gid:
                raise RuntimeError("group not found")
            msg["groupIds"] = [gid]
        return self._call("POST", "/messages", msg).get("id")


def main():
    key = os.environ.get("ALERT_KEY") or os.environ["EZ_PASS"]
    sends = unseal(os.environ["PAYLOAD"], key)["sends"]
    api = Api()
    failed = 0
    for i, s in enumerate(sends, 1):
        who = "group" if s.get("group") else "driver"
        text = restyle(s["text"])[:1500]  # old-format managers' alert -> new layout; anything else unchanged
        try:
            mid = api.send(text, to=s.get("to"), group=s.get("group"))
            print(f"text {i}/{len(sends)} ({who}): sent by API, message id {mid}")
            continue
        except Exception as e:
            print(f"text {i}/{len(sends)} ({who}): API failed ({type(e).__name__}: {e}), trying the website")
        try:
            if not os.path.exists("route-alert.png"):
                banner("route-alert.png")
            ez_web.send(text, "route-alert.png", "Seaside Route Alert",
                        to_number=s["to"][-10:] if s.get("to") else None, group=s.get("group") or "management")
            print(f"text {i}/{len(sends)} ({who}): sent by website")
        except Exception as e:
            failed += 1
            print(f"text {i}/{len(sends)} ({who}): FAILED {type(e).__name__}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
