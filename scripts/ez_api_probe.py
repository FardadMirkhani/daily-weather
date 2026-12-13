"""Delivery check for recent weather texts. Counts go to the log; full replies go to out/ (encrypted)."""
import json, os
import driver_sync_api as s
os.makedirs("out", exist_ok=True)
raw = {}
for mid in ["324208742003", "324196313003"]:
    for path in (f"/message-reports/{mid}", f"/message-reports/{mid}/bounced", f"/message-reports/{mid}/delivery",
                 f"/message-reports/{mid}/contacts?status=bounced", f"/message-reports/{mid}/recipients"):
        st, d = s.ez("GET", path)
        raw[path] = [st, d]
        print(path, st, json.dumps(d.get("delivery")) if isinstance(d, dict) and "delivery" in d else (list(d)[:10] if isinstance(d, dict) else ""))
st, c = s.ez("GET", "/contacts/8584143176")
raw["reza"] = [st, c]
print("Reza contact:", st, {k: c.get(k) for k in ("optOut", "source")} if isinstance(c, dict) else "", "groups:", len(c.get("groups") or []) if isinstance(c, dict) else "")
json.dump(raw, open("out/messages.json", "w"), indent=1)
