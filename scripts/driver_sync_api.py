"""Keep the EZ Texting "Drivers" group in step with Motive's "Active Drivers" group, through both APIs.

Source: Motive users in the Active Drivers group whose status is active (Reza, Dec 1 2026).
- Driver in Motive, not in Drivers: contact created (or added to Drivers if it already exists).
- Same driver (by name) with a different phone: Motive's number is used, the old contact deleted.
- In Drivers but not in Motive's list: deleted (only taken out of Drivers if it is in another group too).
- Office staff (Reza, Darcy, Chris Corona, Armando Lomeli) are never touched. Opted-out contacts are left alone.
MODE=report changes nothing; MODE=apply with REMOVE_INACTIVE=yes does deletions too.
Names and phone numbers only go into out/ (encrypted by the workflow), never into the public log.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request

EZ = "https://a.eztexting.com/v1"
GROUP_ID = "34351329003"        # EZ Texting: Drivers
MOTIVE_GROUP = 259925           # Motive: Active Drivers
MODE = os.environ.get("MODE", "report")
REMOVE = os.environ.get("REMOVE_INACTIVE", "no") == "yes"
KEEP_NAMES = {"reza|mirkhani", "darc|denmark", "chri|corona", "arma|lomeli"}
# On hold until Reza confirms (Dec 1 2026): active in Motive but not yet in the Active Drivers group.
HOLD_NAMES = {"dont|toney", "chri|torres", "jorg|pineda", "jose|peralta", "fran|chavez"}
OUT = "out"
os.makedirs(OUT, exist_ok=True)

def digits(p):
    d = re.sub(r"\D", "", p or "")
    return d[-10:] if len(d) >= 10 else ""

def namekey(first, last):
    """Same person even with small spelling differences: first 4 letters of first name + first word of last name."""
    f = re.sub(r"[^a-z]", "", (first or "").lower())[:4]
    l = ((last or "").lower().split() or [""])[0]
    return f + "|" + re.sub(r"[^a-z]", "", l)

def http(url, method="GET", headers=None, body=None):
    req = urllib.request.Request(url, method=method, headers={"Accept": "application/json", **(headers or {})},
                                 data=json.dumps(body).encode() if body is not None else None)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]

_TOK = {}
def ez(method, path, body=None):
    if "t" not in _TOK:
        st, d = http(EZ + "/tokens/create", "POST", body={"appKey": os.environ["EZ_USER"], "appSecret": os.environ["EZ_PASS"]})
        if st != 200:
            sys.exit(f"EZ Texting API login failed: {st} {d}")
        _TOK["t"] = d["accessToken"]
    return http(EZ + path, method, {"Authorization": "Bearer " + _TOK["t"]}, body)

def motive_drivers():
    key = os.environ["MOTIVE_API_KEY"]
    out, page = [], 1
    while True:
        st, d = http(f"https://api.gomotive.com/v1/users?role=driver&per_page=100&page_no={page}", headers={"X-Api-Key": key})
        if st != 200:
            sys.exit(f"Motive API failed: {st} {d}")
        users = [u.get("user", u) for u in d.get("users", [])]
        for u in users:
            if u.get("status") == "active" and MOTIVE_GROUP in (u.get("group_ids") or []):
                out.append((digits(u.get("phone")), (u.get("first_name") or "").strip(), (u.get("last_name") or "").strip()))
        if len(users) < 100:
            return out
        page += 1

def ez_drivers():
    """All contacts in the Drivers group: {phone: contact}. The API lists every contact; filter by group."""
    members, page = {}, 0
    while True:
        st, d = ez("GET", f"/contacts?size=200&page={page}")
        if st != 200:
            sys.exit(f"EZ Texting contact list failed: {st} {d}")
        for c in d.get("content", []):
            if any(str(g.get("id")) == GROUP_ID for g in c.get("groups") or []):
                members[digits(c.get("phoneNumber"))] = c
        if d.get("last", True):
            return members
        page += 1

def add_contact(ph, first, last):
    st, d = ez("POST", "/contacts", {"phoneNumber": ph, "firstName": first, "lastName": last, "groupIds": [GROUP_ID]})
    if st in (200, 201):
        return "created"
    # already a contact (maybe in another group): add Drivers to its groups
    st2, c = ez("GET", f"/contacts/{ph}")
    if st2 != 200:
        raise RuntimeError(f"add {ph[-4:]}: create {st} {d}; lookup {st2}")
    groups = sorted({str(g["id"]) for g in c.get("groups") or []} | {GROUP_ID})
    st3, d3 = ez("PUT", f"/contacts/{ph}", {"firstName": first or c.get("firstName"), "lastName": last or c.get("lastName"), "groupIds": groups})
    if st3 not in (200, 201, 204):
        raise RuntimeError(f"add {ph[-4:]}: update {st3} {d3}")
    return "added to group"

def remove_contact(ph, c):
    other = [str(g["id"]) for g in c.get("groups") or [] if str(g["id"]) != GROUP_ID]
    if other:
        st, d = ez("PUT", f"/contacts/{ph}", {"firstName": c.get("firstName"), "lastName": c.get("lastName"), "groupIds": other})
        what = "taken out of Drivers"
    else:
        st, d = ez("DELETE", f"/contacts/{ph}")
        what = "deleted"
    if st not in (200, 202, 204):
        raise RuntimeError(f"remove {ph[-4:]}: {st} {d}")
    return what

def main():
    active = motive_drivers()
    members = ez_drivers()
    print(f"Motive Active Drivers group (active): {len(active)} | EZ Texting Drivers group: {len(members)}")
    if len(active) < 20:
        sys.exit("Fewer than 20 drivers came back from Motive; not changing anything")
    protected = {ph for ph, c in members.items() if namekey(c.get("firstName"), c.get("lastName")) in KEEP_NAMES | HOLD_NAMES or c.get("optOut")}
    member_keys = {namekey(c.get("firstName"), c.get("lastName")): ph for ph, c in members.items()}
    motive_phones = {ph for ph, _, _ in active if ph}
    motive_keys = {namekey(f, l) for _, f, l in active}
    add, replace, nophone = [], [], []
    for ph, f, l in active:
        if ph and ph in members:
            continue
        k = namekey(f, l)
        if k in member_keys:
            old = member_keys[k]
            if ph and old not in protected and old not in motive_phones:
                add.append((ph, f, l)); replace.append(old)
            continue
        (add.append((ph, f, l)) if ph else nophone.append(f"{f} {l}"))
    gone = sorted(ph for ph, c in members.items() if ph not in motive_phones and ph not in protected
                  and namekey(c.get("firstName"), c.get("lastName")) not in motive_keys)
    print(f"To add: {len(add)} | number changes: {len(replace)} | no longer in Motive's list: {len(gone)} | "
          f"in Motive with no phone: {len(nophone)} | protected or opted out: {len(protected)}")
    name = lambda ph: f"{members[ph].get('firstName') or ''} {members[ph].get('lastName') or ''}".strip()
    with open(f"{OUT}/sync-report.txt", "w") as f:
        f.write("ADD:\n" + "".join(f"  {p} {a} {b}\n" for p, a, b in add))
        f.write("NUMBER CHANGED (old contact removed):\n" + "".join(f"  {p} {name(p)}\n" for p in replace))
        f.write("NOT IN MOTIVE'S ACTIVE DRIVERS:\n" + "".join(f"  {p} {name(p)}\n" for p in gone))
        f.write("IN MOTIVE, NO PHONE:\n" + "".join(f"  {x}\n" for x in nophone))
    if MODE != "apply":
        print("Report only, nothing changed.")
        return
    if len(replace) > 10 or len(gone) > max(10, len(members) // 4):
        sys.exit("More changes than expected at once; not changing anything, please check")
    for p, a, b in add:
        print("Added:", add_contact(p, a, b))
    if REMOVE:
        for p in replace + gone:
            print("Removed:", remove_contact(p, members[p]))
    print(f"Drivers group after sync: {len(ez_drivers())}")

if __name__ == "__main__":
    main()
