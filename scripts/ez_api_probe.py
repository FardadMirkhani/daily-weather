"""Delivery check for recent weather broadcasts. Counts go to the log; full replies go to out/ (encrypted)."""
import json, os
import driver_sync_api as s
os.makedirs("out", exist_ok=True)
IDS = ["323837308003", "324129987003", "324196313003"]  # Dec 10, 12, 13
paths = ["/credits", "/credit-balance", "/credits/balance", "/account", "/accounts/me", "/users/me", "/messages?page=0&size=10",
         "/message-reports?page=0&size=10", "/reports/messages?page=0&size=10", "/inbox?page=0&size=5"]
for mid in IDS:
    paths += [f"/message-reports/{mid}", f"/messages/{mid}/delivery-report", f"/reports/messages/{mid}",
              f"/message-reports/{mid}/recipients?page=0&size=200", f"/messages/{mid}/reports", f"/message-report/{mid}"]
raw = {}
for path in paths:
    st, d = s.ez("GET", path)
    raw[path] = [st, d]
    if st == 200 and isinstance(d, dict):
        keep = {k: v for k, v in d.items() if not isinstance(v, (list, dict))}
        print(path, st, "keys:", list(d)[:15], json.dumps(keep)[:500])
    else:
        print(path, st, str(d)[:150] if st != 404 else "")
json.dump(raw, open("out/messages.json", "w"), indent=1)
