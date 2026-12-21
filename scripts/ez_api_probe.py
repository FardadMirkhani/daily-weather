"""Read-only: is Reza (3176 / 4341) in Drivers, opted out, and what happened to message 325157135003 for him."""
import json
import driver_sync_api as s
MINE = {"8584143176": "3176", "8582094341": "4341"}
page = 0
while True:
    st, d = s.ez("GET", f"/contacts?size=200&page={page}")
    for c in d.get("content", []):
        ph = s.digits(c.get("phoneNumber"))
        if ph in MINE:
            print(MINE[ph], "contact found | in Drivers:", any(str(g.get("id")) == s.GROUP_ID for g in c.get("groups") or []),
                  "| optOut:", c.get("optOut"), "| status keys:", {k: v for k, v in c.items() if k not in ("phoneNumber", "firstName", "lastName", "email", "note", "custom1", "custom2", "custom3", "custom4", "custom5", "groups")})
    if d.get("last", True): break
    page += 1
for path in ["/messages/325157135003", "/messages/325157135003/report", "/message-reports/325157135003"]:
    st, d = s.ez("GET", path)
    txt = json.dumps(d)
    for ph, tag in MINE.items():
        txt = txt.replace(ph, "<" + tag + ">").replace("1" + "<" + tag + ">", "<" + tag + ">")
    import re
    txt = re.sub(r"\d{10,11}", "<num>", txt)
    print(path, st, txt[:1500])
