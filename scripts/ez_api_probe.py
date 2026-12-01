"""Find how the API puts a contact in a group, using a fake number (555-555-0100); deleted afterwards."""
import driver_sync_api as s
ph, G = "5555550100", s.GROUP_ID
def ingroup():
    st, c = s.ez("GET", f"/contacts/{ph}")
    return st, (any(str(g.get("id")) == G for g in (c.get("groups") or [])) if st == 200 else None), (sorted(c.keys()) if st == 200 else c)
s.ez("DELETE", f"/contacts/{ph}")
tries = [
    ("POST", "/contacts", {"phoneNumber": ph, "firstName": "Test", "lastName": "Sync", "groups": [G]}),
    ("POST", "/contacts", {"phoneNumber": ph, "firstName": "Test", "lastName": "Sync", "groupIds": [int(G)]}),
    ("POST", "/contacts", {"phoneNumber": ph, "firstName": "Test", "lastName": "Sync", "groups": [{"id": G}]}),
]
for i, (m, p, b) in enumerate(tries):
    st, d = s.ez(m, p, b)
    print(i, "create", st, str(d)[:150] if st >= 300 else "", "->", ingroup()[:2])
    s.ez("DELETE", f"/contacts/{ph}")
st, d = s.ez("POST", "/contacts", {"phoneNumber": ph, "firstName": "Test", "lastName": "Sync"})
print("plain create", st)
for i, (m, p, b) in enumerate([
    ("POST", f"/contact-groups/{G}/contacts", {"phoneNumbers": [ph]}),
    ("POST", f"/contact-groups/{G}/contacts", [ph]),
    ("PUT", f"/contacts/{ph}", {"firstName": "Test", "lastName": "Sync", "groupIds": [G]}),
    ("PUT", f"/contacts/{ph}", {"firstName": "Test", "lastName": "Sync", "groups": [G]}),
]):
    st, d = s.ez(m, p, b)
    print("add", i, m, p.replace(G, "G"), st, str(d)[:150] if st >= 300 else "", "->", ingroup()[:2])
print("keys:", ingroup()[2])
s.ez("DELETE", f"/contacts/{ph}")
print("cleanup:", ingroup()[0])
