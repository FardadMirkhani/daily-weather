"""California freeway closures and held traffic from Caltrans' road information page.

The chain-control feed used in roads.py does not list trucks being turned back, this page does. It is
hard-wrapped text, one section per highway, one paragraph per entry.
"""
import html, re, urllib.request

ROUTES = ["5", "8", "10", "15", "40", "80"]
PAGE = "https://roads.dot.ca.gov/roadscell.php?roadnumber=" + ",".join(ROUTES)
_FOUND = None


def fetch():
    req = urllib.request.Request(PAGE, headers={"User-Agent": "daily-weather-broadcast (truck safety text)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def spot(text):
    """'10 mi north of redding /at Fawndale/ (Shasta Co)' -> 'Fawndale, 10 mi north of Redding'."""
    t = re.sub(r"\s*\([\w .,/]+ Co\.?\)", "", text)
    extra = re.search(r"/(?:at |in )?([^/]+)/", t)
    t = re.sub(r"\s*/[^/]+/", "", t).strip(" .")
    t = re.sub(r"\b(of|in|near|at|to|from) (?!the\b)([a-z])(?=\w{2})", lambda m: m[1] + " " + m[2].upper(), t)
    return f"{extra[1].strip()}, {t}" if extra else t


def parse(page):
    """[(route, direction or '', 'CLOSED to tractor-trailers' | 'CLOSED' | 'traffic held', place)]"""
    out = []
    for part in re.split(r"<h3[^>]*>", page)[1:]:
        name, body = part.split("</h3>", 1)
        num = re.search(r"\d+", name)
        if not num or num[0] not in ROUTES or not re.match(r"\s*I\b", name):
            continue
        way = ""
        for p in re.findall(r"<p[^>]*>(.*?)</p>", body.split("<hr")[0], re.S):
            if "<strong>" in p:
                way = ""
            t = re.sub(r"<strong>.*?</strong>", " ", p, flags=re.S)
            t = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", t)).split())
            m = re.search(r"\*\*\s*For (\w+)bound Traffic\s*:?\s*", t, re.I)
            if m:
                way, t = m[1].lower(), t[:m.start()] + t[m.end():]
            head = t.split(" - ")[0]
            d = re.search(r"\b(north|south|east|west)bound\b", head, re.I)
            d = d[1].lower() if d else way
            c = re.match(r"(?:is|are) closed\b\s*(?:\w+bound)?\s*(to (?:all )?.*?)?\s*(?:\bat\b|\bfrom\b|\bin\b|\bnear\b|\bbetween\b|(?=\d))\s*(.*)", head, re.I)
            h = re.match(r"(?:\w+bound )?(?:traffic|trucks?) (?:is|are) being held\s*(?:at|in|near)?\s*(.*)", head, re.I)
            if re.search(r"\b(ramp|rest area|vista point)", head, re.I) or not (c or h):
                continue
            if h:
                out.append(("I-" + num[0], d, "traffic held", spot(h[1])))
                continue
            who = (c[1] or "").lower()
            if re.search(r"permit|pedestrian|bicycl", who):
                continue
            who = " to tractor-trailers" if re.search("tractor|semi", who) else " to trucks" if re.search("truck|commercial", who) \
                else " to high-profile vehicles" if "profile" in who else ""
            out.append(("I-" + num[0], d, "CLOSED" + who, spot(c[2])))
    return list(dict.fromkeys(out))


def found():
    """Today's entries, read once per run. Never blocks the daily send."""
    global _FOUND
    if _FOUND is None:
        try:
            _FOUND = parse(fetch())
        except Exception as e:
            print("Caltrans closure page failed:", e)
            _FOUND = []
    return _FOUND


def portland():
    """I-5 northbound entries, for example 'CLOSED to tractor-trailers: Fawndale, 10 mi north of Redding.'"""
    lines = [f"{what[0].upper()}{what[1:]}: {place}." for r, d, what, place in found() if r == "I-5" and d in ("north", "")]
    return sorted(lines, key=lambda x: not x.startswith("CLOSED"))[:3]


def alerts():
    """One line per route, for example 'CA I-80 CLOSED to tractor-trailers: eastbound at Applegate, westbound at Truckee'."""
    groups = {}
    for r, d, what, place in found():
        if what.startswith("CLOSED"):
            place = place.split(",")[0]
            groups.setdefault((r, what), []).append((d + "bound " if d else "") + ("" if re.match(r"\d", place) else "at ") + place)
    return [f"CA {r} {what}: " + ", ".join(p[:2]) for (r, what), p in groups.items()]
