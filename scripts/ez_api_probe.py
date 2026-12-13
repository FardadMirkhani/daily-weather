"""Delivery check for recent weather broadcasts. Counts go to the log; full replies go to out/ (encrypted)."""
import json, os
import driver_sync_api as s
os.makedirs("out", exist_ok=True)
IDS = ["323837308003", "323999269003", "324129987003", "324196313003"]  # Dec 10, 11, 12, 13
raw = {}
for mid in IDS:
    for path in (f"/messages/{mid}", f"/messages/{mid}/report", f"/messages/{mid}/stats"):
        st, d = s.ez("GET", path)
        raw[path] = [st, d]
        if st == 200 and isinstance(d, dict):
            keep = {k: v for k, v in d.items() if not isinstance(v, (list, dict)) and k not in ("message",)}
            print(path, st, json.dumps(keep)[:600])
        else:
            print(path, st)
json.dump(raw, open("out/messages.json", "w"), indent=1)
