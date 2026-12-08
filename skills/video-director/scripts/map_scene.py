#!/usr/bin/env python3
"""Scene building blocks for animated area maps (rendered by bin/map_render).

  from map_scene import Proj, base_layers, walkshed, cam, render
  P = Proj(lat0, lon0)                         world metres (Web Mercator, relative to the origin)
  layers = base_layers("osm.json", P)          land, parks, water, buildings, roads by class, rail — styled
  glow = walkshed(net, [(lat,lon)...], P, 300)  street segments reached within N seconds of walking (honest service area)
  scene = {"w":1080,"h":1920,"fps":30,"dur":30,"camera":[cam(0, lat, lon, 2.0)...],"layers":layers+...}
  render(scene, "out.mp4"); stills(scene, [1, 5], "qa/frame")

The style is a calm, light map so brand yellow and transit colours carry the meaning. Change STYLE per brand.
Map data © OpenStreetMap contributors (ODbL): put CREDIT on screen in every video that shows the map.
"""
import heapq, json, math, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo  # noqa: E402

CREDIT = "© OpenStreetMap contributors"
STYLE = {
    "bg": "#F2EFE9", "park": "#D5E8C9", "water": "#AFD3EC", "building": "#E3DFD7", "building_edge": "#D6D1C7",
    "road": "#FFFFFF", "road_casing": "#DAD5CB", "major": "#FFFFFF", "major_casing": "#D2CBBE",
    "foot": "#FBFAF7", "rail": "#B9B4AA", "campus": "#ECE6DA",
}
ROADS = [  # (highway classes, width in metres, min px, casing px, key)
    (("footway", "pedestrian", "path", "steps", "corridor", "living_street"), 3.0, 1.2, 0, "foot"),
    (("service", "track"), 4.5, 1.0, 1, "road"),
    (("residential", "unclassified", "road"), 7.0, 1.5, 1.5, "road"),
    (("tertiary", "tertiary_link"), 11.0, 2.0, 2, "road"),
    (("secondary", "secondary_link"), 15.0, 2.5, 2, "major"),
    (("primary", "primary_link", "trunk", "trunk_link", "motorway", "motorway_link"), 22.0, 3.0, 2.5, "major"),
]


class Proj:
    def __init__(self, lat0, lon0):
        self.x0, self.y0 = geo.merc(lat0, lon0)

    def __call__(self, lat, lon):
        x, y = geo.merc(lat, lon)
        return [round(x - self.x0, 2), round(y - self.y0, 2)]


def cam(t, lat, lon, mpp, P, ease="inout", rot=0):
    x, y = P(lat, lon)
    return {"t": t, "x": x, "y": y, "mpp": mpp, "ease": ease, "rot": rot}


def _ways(osm):
    d = json.load(open(osm)) if isinstance(osm, str) else osm
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in d["elements"] if e["type"] == "node"}
    for w in (e for e in d["elements"] if e["type"] == "way"):
        ps = [nodes[n] for n in w["nodes"] if n in nodes]
        if len(ps) > 1:
            yield w.get("tags", {}), ps


def base_layers(osm, P, style=STYLE, max_mpp=None):
    """Static map layers, bottom to top. max_mpp hides fine detail when zoomed out (buildings, footways)."""
    S = style
    areas = {"park": [], "water": [], "building": [], "campus": []}
    lines = {k: [] for k in ("foot", "road", "major")}
    widths = {}
    rail = []
    for t, ps in _ways(osm):
        g = [P(a, b) for a, b in ps]
        if t.get("building"):
            areas["building"].append(g)
        elif t.get("leisure") in ("park", "garden") or t.get("landuse") in ("grass", "forest", "park", "recreation_ground") or t.get("natural") == "wood":
            areas["park"].append(g)
        elif t.get("natural") == "water" or t.get("waterway") == "riverbank":
            areas["water"].append(g)
        elif t.get("amenity") == "university":
            areas["campus"].append(g)
        elif t.get("railway") in ("rail", "subway", "light_rail") and t.get("tunnel") not in ("yes",) and t.get("layer", "0")[:1] != "-":
            rail.append(g)
        elif t.get("highway"):
            for classes, wm, mpx, cpx, key in ROADS:
                if t["highway"] in classes:
                    k = f"{key}:{wm}"
                    lines.setdefault(k, []).append(g)
                    widths[k] = (wm, mpx, cpx, key)
    L = [{"type": "area", "geom": areas["campus"], "fill": S["campus"]},
         {"type": "area", "geom": areas["park"], "fill": S["park"]},
         {"type": "area", "geom": areas["water"], "fill": S["water"]},
         {"type": "area", "geom": areas["building"], "fill": S["building"], "stroke": S["building_edge"], "stroke_px": 1, "max_mpp": 3.5}]
    order = sorted(widths, key=lambda k: widths[k][0])
    for k in order:  # casings first, then fills, so crossings join cleanly
        wm, mpx, cpx, key = widths[k]
        if cpx:
            L.append({"type": "lines", "geom": lines[k], "width_m": wm + 2.5, "min_px": mpx + 2 * cpx,
                      "color": S["major_casing"] if key == "major" else S["road_casing"]})
    for k in order:
        wm, mpx, cpx, key = widths[k]
        L.append({"type": "lines", "geom": lines[k], "width_m": wm, "min_px": mpx, "color": S[key], **({"max_mpp": 4} if key == "foot" else {})})
    if rail:
        L.append({"type": "lines", "geom": rail, "width_px": 4, "color": S["rail"], "dash_px": [14, 8]})
    return L


def walkshed(net, sources, P, max_s=300, speed=1.2):
    """Multi-source shortest walk from the given points; every street segment reached within max_s seconds,
    tagged with the walking seconds at its far end (map_render reveals it at that time / glow 'speed')."""
    dist, pq = {}, []
    for ll in sources:
        n = net.nearest(ll)
        d0 = geo.hav(ll, net.nodes[n]) / speed
        if d0 < dist.get(n, 1e18):
            dist[n] = d0
            heapq.heappush(pq, (d0, n))
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e18) or d > max_s:
            continue
        for v, m, _ in net.adj[u]:
            nd = d + m / speed
            if nd < dist.get(v, 1e18):
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    segs, seen = [], set()
    for u, d in dist.items():
        if d > max_s:
            continue
        for v, m, _ in net.adj[u]:
            if (v, u) in seen or dist.get(v, 1e18) > max_s:
                continue
            seen.add((u, v))
            a, b = P(*net.nodes[u]), P(*net.nodes[v])
            segs.append([a[0], a[1], b[0], b[1], round(max(d, dist[v]), 1)])
    return segs


def write(scene, path):
    json.dump(scene, open(path, "w"), ensure_ascii=False)
    return path


def _bin():
    b = os.path.join(HERE, "bin", "map_render")
    if not os.path.exists(b):
        raise SystemExit("bin/map_render missing: run scripts/bootstrap.sh")
    return b


def render(scene, out):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(scene, f, ensure_ascii=False)
    r = subprocess.run([_bin(), f.name, out], capture_output=True, text=True, timeout=1800)
    os.unlink(f.name)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    return out


def stills(scene, times, prefix):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(scene, f, ensure_ascii=False)
    subprocess.run([_bin(), f.name, "-", "--frames", ",".join(f"{t:.2f}" for t in times), prefix], check=True, timeout=600,
                   capture_output=True)
    os.unlink(f.name)
    return [f"{prefix}_{t:05.2f}.png" for t in times]


def _rings(ways):
    """Join open ways (lists of points) end to end into closed rings (OSM multipolygon outers)."""
    ways = [list(w) for w in ways if len(w) > 1]
    rings = []
    while ways:
        cur = ways.pop()
        changed = True
        while changed and cur[0] != cur[-1]:
            changed = False
            for i, w in enumerate(ways):
                if w[0] == cur[-1]: cur += w[1:]
                elif w[-1] == cur[-1]: cur += w[-2::-1]
                elif w[-1] == cur[0]: cur = w[:-1] + cur
                elif w[0] == cur[0]: cur = w[::-1][:-1] + cur
                else: continue
                ways.pop(i); changed = True; break
        rings.append(cur)
    return rings


def city_layers(osm, P, style=STYLE, lines_alpha=0.9):
    """City-scale layers from a 'city' fetch: water (relations assembled), parks, main roads, subway lines in their
    own colours (OSM 'colour' tag). Returns (layers, stations[{name, name_en, lat, lon}], lines[{ref, name, colour}])."""
    d = json.load(open(osm)) if isinstance(osm, str) else osm
    nodes = {e["id"]: (e["lat"], e["lon"]) for e in d["elements"] if e["type"] == "node"}
    ways = {e["id"]: e for e in d["elements"] if e["type"] == "way"}
    pts = lambda w: [nodes[n] for n in w["nodes"] if n in nodes]
    water, parks, roads, subway, legend = [], [], {"motorway": [], "trunk": [], "primary": [], "secondary": []}, {}, {}
    for e in d["elements"]:
        t = e.get("tags", {})
        if e["type"] == "relation":
            outers = [pts(ways[m["ref"]]) for m in e["members"] if m["type"] == "way" and m["ref"] in ways and m.get("role") in ("outer", "")]
            if t.get("natural") == "water" or t.get("waterway") == "riverbank":
                water += [[P(*p) for p in r] for r in _rings(outers) if len(r) > 3]
            elif t.get("leisure") == "park":
                parks += [[P(*p) for p in r] for r in _rings(outers) if len(r) > 3]
            elif t.get("route") == "subway":
                col = t.get("colour") or t.get("color") or "#888888"
                key = t.get("ref") or t.get("name", "?")
                for m in e["members"]:
                    if m["type"] == "way" and m["ref"] in ways and not m.get("role"):
                        subway.setdefault(col, []).append([P(*p) for p in pts(ways[m["ref"]])])
                legend.setdefault(col, {"ref": key, "name": t.get("name", ""), "colour": col})
        elif e["type"] == "way":
            if t.get("natural") == "water":
                water.append([P(*p) for p in pts(e)])
            elif t.get("leisure") == "park":
                parks.append([P(*p) for p in pts(e)])
            elif t.get("highway") in ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "secondary"):
                roads[t["highway"].replace("_link", "")].append([P(*p) for p in pts(e)])
    L = [{"type": "area", "geom": parks, "fill": style["park"]}, {"type": "area", "geom": water, "fill": style["water"]}]
    for k, wpx in (("secondary", 1.2), ("primary", 2.0), ("trunk", 3.0), ("motorway", 3.5)):
        L.append({"type": "lines", "geom": roads[k], "width_px": wpx + 1.5, "color": style["major_casing"]})
        L.append({"type": "lines", "geom": roads[k], "width_px": wpx, "color": "#FFFFFF"})
    for col, g in subway.items():
        L.append({"type": "lines", "geom": g, "width_px": 4, "color": col, "alpha": lines_alpha, "_subway": legend[col]["ref"]})
    stations = [{"name": e["tags"].get("name", ""), "name_en": e["tags"].get("name:en", ""), "lat": e["lat"], "lon": e["lon"]}
                for e in d["elements"] if e["type"] == "node" and e.get("tags", {}).get("railway") == "station"]
    return L, stations, list(legend.values())
