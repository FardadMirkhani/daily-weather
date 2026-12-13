"""Take Reza's second phone (3176) out of the Drivers group; the contact itself is kept."""
import driver_sync_api as s
st, d = s.ez("DELETE", f"/contact-groups/{s.GROUP_ID}/contacts?phoneNumbers=8584143176")
print("group remove (3176):", st)
m = s.ez_drivers()
print("in Drivers: (3176)", "8584143176" in m, "| (4341)", "8582094341" in m, "| group size:", len(m))
