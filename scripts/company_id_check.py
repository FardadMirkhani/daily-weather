"""One-off check: is Motive's driver_company_id filled in for active drivers, and what does it look like?
Prints only counts and masked shapes (digits -> 9, letters -> A), never names or the IDs themselves."""
import json, os, re, urllib.request
from collections import Counter

def get(page):
    req = urllib.request.Request(f"https://api.gomotive.com/v1/users?role=driver&status=active&per_page=100&page_no={page}",
                                 headers={"X-Api-Key": os.environ["MOTIVE_API_KEY"], "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return [u.get("user", u) for u in json.loads(r.read()).get("users", [])]

users, page = [], 1
while True:
    batch = get(page); users += batch
    if len(batch) < 100: break
    page += 1
shape = lambda v: re.sub(r"[A-Za-z]", "A", re.sub(r"\d", "9", str(v)))
ids = [u.get("driver_company_id") for u in users]
print(f"active drivers: {len(users)}, with driver_company_id: {sum(1 for i in ids if i)}")
print("id shapes:", Counter(shape(i) for i in ids if i).most_common(5))
print("username shapes:", Counter(shape(u.get('username') or '') for u in users).most_common(3))
print("same as username:", sum(1 for u in users if u.get("driver_company_id") and u.get("driver_company_id") == u.get("username")))
dig = lambda s: re.sub(r"\D", "", str(s or ""))
print("company id = digits of username:", sum(1 for u in users if u.get("driver_company_id") and dig(u.get("username")) == str(u["driver_company_id"])))
print("no company id but username is 7 digits + letter:", sum(1 for u in users if not u.get("driver_company_id") and re.fullmatch(r"\d{7}[A-Za-z]", u.get("username") or "")))
