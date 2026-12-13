"""Put Reza's number back into the Drivers group and confirm."""
import driver_sync_api as s
ph = "8584143176"
st, d = s.ez("POST", f"/contact-groups/{s.GROUP_ID}/contacts?phoneNumbers={ph}")
print("group add:", st)
st, c = s.ez("GET", f"/contacts/{ph}")
print("Reza in Drivers now:", any(str(g.get("id")) == s.GROUP_ID for g in c.get("groups") or []))
print("Drivers group size:", len(s.ez_drivers()))
