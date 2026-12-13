"""Put Reza's second phone back into the Drivers group and confirm (no numbers printed)."""
import driver_sync_api as s
ph = "8582094341"
st, d = s.ez("POST", f"/contact-groups/{s.GROUP_ID}/contacts?phoneNumbers={ph}")
print("group add #2 (4341):", st)
m = s.ez_drivers()
print("in Drivers: #1 (3176)", "8584143176" in m, "| #2 (4341)", ph in m, "| group size:", len(m))
