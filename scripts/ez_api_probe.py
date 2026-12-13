"""Check Reza's two numbers in EZ Texting (no names or numbers printed)."""
import driver_sync_api as s
for label, ph in (("Verizon/AT&T #1 (3176)", "8584143176"), ("#2 (4341)", "8582094341")):
    st, c = s.ez("GET", f"/contacts/{ph}")
    if st != 200:
        print(label, "contact lookup:", st); continue
    print(label, "exists | in Drivers:", any(str(g.get("id")) == s.GROUP_ID for g in c.get("groups") or []),
          "| other groups:", sum(str(g.get("id")) != s.GROUP_ID for g in c.get("groups") or []),
          "| opted out:", c.get("optOut"), "| named Reza Mirkhani:", s.namekey(c.get("firstName"), c.get("lastName")) == "reza|mirkhani",
          "| source:", c.get("source"))
