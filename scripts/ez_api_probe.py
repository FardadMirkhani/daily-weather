"""Read-only: which protected contacts are in Drivers, and today's delivery counts. Written to the encrypted output only."""
import json, os, re
import driver_sync_api as s
os.makedirs("out", exist_ok=True)
lines, page = [], 0
while True:
    st, d = s.ez("GET", f"/contacts?size=200&page={page}")
    for c in d.get("content", []):
        key = s.namekey(c.get("firstName"), c.get("lastName"))
        if key in s.KEEP_NAMES | s.HOLD_NAMES or s.kept_phone(s.digits(c.get("phoneNumber"))) or c.get("optOut"):
            lines.append(f"{key} | {c.get('firstName')} {c.get('lastName')} | in Drivers: {any(str(g.get('id')) == s.GROUP_ID for g in c.get('groups') or [])} | optOut: {c.get('optOut')}")
    if d.get("last", True): break
    page += 1
st, d = s.ez("GET", "/message-reports/326135344003")
lines.append(f"{st} " + re.sub(r"\d{10,11}", "<num>", json.dumps(d))[:1500])
for path in ("/messages/326135344003", "/messages?size=2&sort=createdAt,desc"):
    st, d = s.ez("GET", path)
    lines.append(f"{path} {st} " + re.sub(r"\d{10,11}", "<num>", json.dumps(d))[:6000])
open("out/probe.txt", "w").write("\n".join(lines))
print("done")
