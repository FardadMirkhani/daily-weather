"""End-to-end test of the sync's own add/remove with a fake number (555-555-0100)."""
import driver_sync_api as s
ph = "5555550100"
print("add:", s.add_contact(ph, "Test", "Sync"))
print("in Drivers now:", ph in s.ez_drivers())
st, c = s.ez("GET", f"/contacts/{ph}")
print("remove:", s.remove_contact(ph, c))
print("lookup after:", s.ez("GET", f"/contacts/{ph}")[0])
