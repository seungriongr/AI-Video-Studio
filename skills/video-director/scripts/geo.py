#!/usr/bin/env python3
"""Map data for area-guide videos: OpenStreetMap download, walking routes on the real street network.

Standard library only. Map data © OpenStreetMap contributors (ODbL): every video that shows it must credit
"© OpenStreetMap contributors". Never invent a place: places come from a places file whose every entry carries a
source; routes come from the street network, not from straight lines.

  geo.py fetch <south,west,north,east> <out.json> [--city] download streets, buildings, parks, rail, exits (Overpass);
                                                           --city: main roads, river, parks, subway lines only
  geo.py route <osm.json> <lat,lon> <lat,lon> [--speed 1.2] shortest walk: metres, minutes, polyline
  geo.py matrix <osm.json> <places.json> [--out f.json]     every origin (exit / landmark) x every branch
places.json: {"origins":[{"id","name","lat","lon","kind","source"}], "branches":[{"id","name","lat","lon","source"}]}
"""
import heapq, json, math, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "ai-video-studio-geo/1.0"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]
# ways a pedestrian can use; Korean OSM rarely maps sidewalks separately, so roads count (people walk beside them)
WALK = {"footway", "pedestrian", "path", "steps", "living_street", "residential", "service", "unclassified",
        "tertiary", "secondary", "primary", "tertiary_link", "secondary_link", "primary_link", "corridor", "track",
        "crossing", "road"}
NOWALK = {"motorway", "motorway_link", "trunk", "trunk_link"}
R = 6378137.0


CITY_Q = """[out:json][timeout:180];
(way["highway"~"^(motorway|trunk|primary|secondary)$"]{B};relation["natural"="water"]{B};way["natural"="water"]["name"]{B};
relation["waterway"="riverbank"]{B};relation["leisure"="park"]["name"]{B};way["leisure"="park"]["name"]{B};
relation["route"="subway"]{B};node["railway"="station"]["station"="subway"]{B};node["railway"="station"]["subway"="yes"]{B};);
(._;>;);out body;"""


def fetch(bbox, out, profile="area"):
    """profile 'area' = every street and building (a few km); 'city' = main roads, water, parks, subway lines."""
    s, w, n, e = bbox
    B = f"({s},{w},{n},{e})"
    q = CITY_Q.replace("{B}", B) if profile == "city" else f"""[out:json][timeout:120];
(way["highway"]{B};way["building"]{B};way["leisure"~"park|garden"]{B};way["landuse"~"grass|forest|park|recreation_ground"]{B};
way["natural"~"water|wood"]{B};way["waterway"="river"]{B};node["railway"~"subway_entrance|station"]{B};way["railway"]{B};
nwr["tourism"~"attraction|museum"]{B};nwr["shop"~"mall|department_store"]{B};nwr["amenity"="university"]{B};
nwr["highway"="elevator"]{B};);(._;>;);out body;"""
    last = None
    for attempt in range(4):
        host = OVERPASS[attempt % len(OVERPASS)]
        try:
            raw = urllib.request.urlopen(urllib.request.Request(
                host, data=urllib.parse.urlencode({"data": q}).encode(), headers=UA), timeout=180).read()
            d = json.loads(raw)
            d["_meta"] = {"bbox": bbox, "fetched": time.strftime("%Y-%m-%d"), "source": host,
                          "licence": "© OpenStreetMap contributors, ODbL"}
            json.dump(d, open(out, "w"))
            return len(d["elements"])
        except Exception as ex:  # public servers are busy at times
            last = ex
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"Overpass failed: {last}")


def merc(lat, lon):
    """Web Mercator metres (fine for one city; distances use haversine)."""
    x = math.radians(lon) * R
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * R
    return x, y


def hav(a, b):
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


class Net:
    """Walking graph from an OSM json (as written by fetch)."""

    def __init__(self, osm):
        d = json.load(open(osm)) if isinstance(osm, str) else osm
        self.nodes = {e["id"]: (e["lat"], e["lon"]) for e in d["elements"] if e["type"] == "node"}
        self.adj = {}
        self.ways = [e for e in d["elements"] if e["type"] == "way"]
        for w in self.ways:
            t = w.get("tags", {})
            hw = t.get("highway")
            if hw not in WALK or hw in NOWALK or t.get("foot") == "no" or t.get("access") == "private":
                continue
            ns = [n for n in w["nodes"] if n in self.nodes]
            for a, b in zip(ns, ns[1:]):
                m = hav(self.nodes[a], self.nodes[b]) * (1.6 if hw == "steps" else 1.0)  # steps are slower with a case
                self.adj.setdefault(a, []).append((b, m, hw))
                self.adj.setdefault(b, []).append((a, m, hw))

    def nearest(self, ll):
        return min(self.adj, key=lambda n: hav(self.nodes[n], ll))

    def route(self, a, b):
        """Shortest walk between two (lat, lon); includes the short straight legs to and from the network."""
        s, t = self.nearest(a), self.nearest(b)
        dist, prev, pq = {s: 0.0}, {}, [(0.0, s)]
        while pq:
            d, u = heapq.heappop(pq)
            if u == t:
                break
            if d > dist.get(u, 1e18):
                continue
            for v, m, _ in self.adj[u]:
                nd = d + m
                if nd < dist.get(v, 1e18):
                    dist[v], prev[v] = nd, u
                    heapq.heappush(pq, (nd, v))
        if t not in dist:
            return None
        path, u = [t], t
        while u != s:
            u = prev[u]
            path.append(u)
        pts = [tuple(a)] + [self.nodes[n] for n in reversed(path)] + [tuple(b)]
        metres = dist[t] + hav(a, self.nodes[s]) + hav(self.nodes[t], b)
        return {"metres": round(metres), "line": [[round(p[0], 7), round(p[1], 7)] for p in pts],
                "snap_m": round(max(hav(a, self.nodes[s]), hav(self.nodes[t], b)))}


def minutes(metres, speed=1.2):
    """Walking minutes with a suitcase; whole minutes, at least 1."""
    return max(1, round(metres / speed / 60))


def matrix(osm, places, speed=1.2):
    net = Net(osm)
    p = json.load(open(places)) if isinstance(places, str) else places
    out = []
    for o in p["origins"]:
        for b in p["branches"]:
            r = net.route((o["lat"], o["lon"]), (b["lat"], b["lon"]))
            if r:
                out.append({"from": o["id"], "to": b["id"], "metres": r["metres"],
                            "minutes": minutes(r["metres"], speed), "straight_m": round(hav((o["lat"], o["lon"]), (b["lat"], b["lon"]))),
                            "snap_m": r["snap_m"], "line": r["line"]})
    return out


def best_per_origin(mx):
    """The branch with the shortest real walk from each origin (ties within 30 m listed together)."""
    res = {}
    for m in mx:
        res.setdefault(m["from"], []).append(m)
    return {o: sorted(v, key=lambda m: m["metres"]) for o, v in res.items()}


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "fetch":
        print(fetch([float(x) for x in a[1].split(",")], a[2], "city" if "--city" in a else "area"), "elements ->", a[2])
    elif a[0] == "route":
        sp = float(a[a.index("--speed") + 1]) if "--speed" in a else 1.2
        r = Net(a[1]).route(tuple(map(float, a[2].split(","))), tuple(map(float, a[3].split(","))))
        print(json.dumps({**r, "minutes": minutes(r["metres"], sp), "line": f"{len(r['line'])} points"}) if r else "no route")
    elif a[0] == "matrix":
        mx = matrix(a[1], a[2])
        if "--out" in a:
            json.dump(mx, open(a[a.index("--out") + 1], "w"), ensure_ascii=False, indent=1)
        for o, v in best_per_origin(mx).items():
            print(o, " | ".join(f"{m['to']} {m['metres']} m ~{m['minutes']} min" for m in v))
    else:
        sys.exit(__doc__)
