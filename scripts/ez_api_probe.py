"""Managers in Drivers: switch Reza to his 3176 line and report each manager (no numbers printed)."""
import driver_sync_api as s
print("put 3176 in Drivers:", s.ez("POST", f"/contact-groups/{s.GROUP_ID}/contacts?phoneNumbers=8584143176")[0])
print("take 4341 out of Drivers:", s.ez("DELETE", f"/contact-groups/{s.GROUP_ID}/contacts?phoneNumbers=8582094341")[0])
found = {k: [] for k in s.KEEP_NAMES}
page = 0
while True:
    st, d = s.ez("GET", f"/contacts?size=200&page={page}")
    for c in d.get("content", []):
        k = s.namekey(c.get("firstName"), c.get("lastName"))
        if k in found:
            found[k].append((any(str(g.get("id")) == s.GROUP_ID for g in c.get("groups") or []), bool(c.get("optOut"))))
    if d.get("last", True): break
    page += 1
for k, v in sorted(found.items()):
    print("manager", k, "contacts:", len(v), "| in Drivers:", [x[0] for x in v], "| opted out:", [x[1] for x in v])
m = s.ez_drivers()
print("Reza 3176 in Drivers:", "8584143176" in m, "| 4341 in Drivers:", "8582094341" in m, "| group size:", len(m))
