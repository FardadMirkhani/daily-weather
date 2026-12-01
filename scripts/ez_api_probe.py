"""Group add/remove via query parameter, fake number (555-555-0100); deleted afterwards."""
import driver_sync_api as s
ph, G = "5555550100", s.GROUP_ID
def ingroup():
    st, c = s.ez("GET", f"/contacts/{ph}")
    return st, (any(str(g.get("id")) == G for g in (c.get("groups") or [])) if st == 200 else None)
s.ez("DELETE", f"/contacts/{ph}")
print("create", s.ez("POST", "/contacts", {"phoneNumber": ph, "firstName": "Test", "lastName": "Sync"})[0])
st, d = s.ez("POST", f"/contact-groups/{G}/contacts?phoneNumbers={ph}")
print("group add", st, str(d)[:150] if st >= 300 else "", "->", ingroup())
st, d = s.ez("DELETE", f"/contact-groups/{G}/contacts?phoneNumbers={ph}")
print("group remove", st, str(d)[:150] if st >= 300 else "", "->", ingroup())
st, d = s.ez("PATCH", f"/contacts/{ph}", {"firstName": "Test2"})
print("patch", st, str(d)[:120] if st >= 300 else "")
s.ez("DELETE", f"/contacts/{ph}")
print("cleanup:", ingroup()[0])
