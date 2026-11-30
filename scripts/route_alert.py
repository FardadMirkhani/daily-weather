"""Send the winter-route bot's alert texts through the EZ Texting website.

The bot (AWS Lambda) starts the "Route alert text" workflow with one sealed PAYLOAD: encrypted and
signed with a key derived from the EZ Texting password, because this repo and its run inputs are public.
Inside: {"sends": [{"to": "8581234567", "text": ...} | {"group": "management", "text": ...}]}.
Nothing private (numbers, names, message text) is printed.
"""
import base64, hashlib, hmac, json, os, sys, zlib

sys.path.insert(0, os.path.dirname(__file__))
import ez_web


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


def main():
    key = os.environ.get("ALERT_KEY") or os.environ["EZ_PASS"]
    sends = unseal(os.environ["PAYLOAD"], key)["sends"]
    banner("route-alert.png")
    failed = 0
    for i, s in enumerate(sends, 1):
        who = "group" if s.get("group") else "driver"
        try:
            ez_web.send(s["text"][:1500], "route-alert.png", "Seaside Route Alert",
                        to_number=("1" + s["to"]) if s.get("to") else None, group=s.get("group") or "management")
            print(f"text {i}/{len(sends)} ({who}): sent")
        except Exception as e:
            failed += 1
            print(f"text {i}/{len(sends)} ({who}): FAILED {type(e).__name__}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
