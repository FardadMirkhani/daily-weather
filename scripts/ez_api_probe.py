"""Write test of the EZ Texting contacts API with a fake number (555-555-0100): create in Drivers, read, delete."""
import os, sys
sys.argv = ["x"]
import driver_sync_api as s
ph = "5555550100"
print("create:", s.add_contact(ph, "Test", "Sync"))
st, c = s.ez("GET", f"/contacts/{ph}")
print("lookup:", st, "in Drivers:", any(str(g.get("id")) == s.GROUP_ID for g in (c.get("groups") or [])) if st == 200 else c)
print("remove:", s.remove_contact(ph, c if st == 200 else {}))
st, _ = s.ez("GET", f"/contacts/{ph}")
print("after delete lookup:", st)
