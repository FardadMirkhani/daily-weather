"""Read-only look at the EZ Texting contacts API. Shapes go to the log, contents to out/ (encrypted)."""
import json, os, urllib.error, urllib.request
os.makedirs("out", exist_ok=True)
import send
G = "34351329003"
def get(path):
    req = urllib.request.Request(send.API + path, headers={"Authorization": "Bearer " + send.token(), "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]
for i, p in enumerate(["/contact-groups", f"/contact-groups/{G}", f"/contacts?groupIds={G}&size=200",
                       f"/contacts?groupId={G}&size=200", f"/contact-groups/{G}/contacts?size=200", "/contacts?size=5"]):
    st, d = get(p)
    shape = (list(d.keys()) if isinstance(d, dict) else type(d).__name__) if not isinstance(d, str) else d[:200]
    n = len(d.get("content", d.get("items", []))) if isinstance(d, dict) else None
    print(p, st, shape, "items:", n, "total:", d.get("totalElements", d.get("total")) if isinstance(d, dict) else None)
    json.dump(d, open(f"out/probe-{i}.json", "w"))
