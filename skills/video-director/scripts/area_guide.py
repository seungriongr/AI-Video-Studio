#!/usr/bin/env python3
"""Mode B (Area Discovery) from data: one generic generator for every area — no per-area code.

An area is a small JSON config (which station, which branches, names per language); everything shown or spoken is
computed from data and re-checked: exits from OpenStreetMap, walks on the real street network (geo.py), hours and
addresses from the branch database, photos only from an owned-visuals index (store_visuals.py). A brand "area pack"
(JSON, kept with the brand profile, never in this repo) holds the brand wording as templates with {placeholders}.

  area_guide.py facts <area.json> <project>                 -> <project>/area/facts.json + facts.md (evidence per claim)
  area_guide.py texts <area.json> <project> --tag T          -> voice/<L>_<T>.narration.json/.txt/.rows.json per language
  area_guide.py scene <area.json> <project> --tag T [--lang L] [--no-render] [--stills]
                                                            -> render/<L>_<T>_map.mp4 + specs/<L>_<T>.json (sections
                                                               timed by voice/<L>_<T>.timing.json when it exists)
  area_guide.py copyok <area.json> <project> --tag T --lang L --verdict pass|fail --by R [--notes N]
       records the pre-TTS copy review (texts writes voice/<L>_<T>.copy_review.md; run stops with NEEDS COPY REVIEW until a
       "pass" exists for exactly the current spoken + on-screen text — any later edit needs a new review)
  area_guide.py score <project> --tag T --overall 7.5 [--lang L] [--source S] [--note N]   log an independent review score
  area_guide.py status <project>        builds / machine time / scores vs the budget -> CONTINUE or STOP (Adaptive iteration)
  area_guide.py run <area.json> <project> --tag T [--lang L] [--preview]
       the whole chain: facts -> texts -> (needs voice/<L>_<T>.vrew.wav + .vrew.srt from the TTS tool) -> srt_split ->
       voice_timing -> scene -> voice_fit -> voice_timing --place -> build -> check -> qa [-> preview render];
       every step is timed into <project>/area/metrics.jsonl. Without the voice files it stops after `texts` and says so.

Evidence rules (L1, never overridden):
  - a branch coordinate marked CONFIRMED is used as is; one marked INFERRED needs "street" in the config: the walk is
    then measured to every node of that street and the minutes are shown only when the whole street gives the same
    whole minute (otherwise a range); without "street" the build stops;
  - hours must parse ("매일 09:00-18:30" = daily; "10:00-20:00" = closing days unknown -> "see website" note);
  - every headline/chooser claim is recomputed here; nothing is typed by hand.
area.json: {"slug","date","db","osm","visuals","brand","pack","draft_prefix","langs":["TW","JA","EN"],
            "station":{"osm_node","name":{L:..}}, "area":{L:..}, "kicker":"OLD TOWN GUIDE",
            "branches":[{"id","name":{L:..},"partner":"…"|"","street":"Market Street"(only if INFERRED)}]}
"""
import hashlib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo, map_scene as M, store_visuals as SV, design_kit as K, sfx as SFX  # noqa: E402

CODE = {"TW": "zh-TW", "JA": "ja", "EN": "en"}
GLYPH = "ABCDEFGH"
# the generic, non-brand part of each language: fonts, exit and time wording (brand wording lives in the pack)
ZH = "〇一二三四五六七八九十"


def zh_num(n, measure=False):
    if measure and n == 2: return "兩"
    if n <= 10: return ZH[n]
    if n < 20: return "十" + (ZH[n - 10] if n > 10 else "")
    return ZH[n // 10] + "十" + (ZH[n % 10] if n % 10 else "")


EN_NUM = "zero one two three four five six seven eight nine ten eleven twelve".split()


def say_time(code, hm, when):
    """spoken clock time; when = 'open' | 'close'"""
    h, m = map(int, hm.split(":"))
    if code == "zh-TW":
        pre = "早上" if h < 12 else "中午" if h < 13 else "下午" if h < 18 else "晚上"
        h12 = h if h <= 12 else h - 12
        return f"{pre}{zh_num(h12)}點" + ("半" if m == 30 else f"{zh_num(m)}分" if m else "")
    if code == "ja":
        mm = "半" if m == 30 else f"{m}分" if m else ""
        if h >= 19: return f"夜{h - 12}時" + mm
        if h >= 16: return f"夕方{h - 12}時" + mm
        if h >= 12: return f"昼{h if h == 12 else h - 12}時" + mm
        return ("朝" if h < 12 else "") + f"{h}時" + ("半" if m == 30 else f"{m}分" if m else "")
    if (h, m) == (12, 0): return "noon"
    h12 = h if h <= 12 else h - 12
    return f"{h12}" + (f":{m:02d}" if m else "") + (" a.m." if h < 12 else " p.m.")


LANG = {
    "TW": dict(font="PingFangTC-Semibold", reg="PingFangTC-Regular", num=lambda n: zh_num(n, True), exitnum=lambda e: zh_num(int(e)),
               walk=lambda ex, m, mn: f"{ex}號出口 · {m} m · 步行約{mn}分鐘", hours=lambda h, d=False: f"{'每日' if d else '營業'} {h}", sep="·", rng="–",
               exits=lambda ns: "·".join(ns) + "號出口", or_=" 或 ", say_or="或"),
    "JA": dict(font="HiraginoSans-W6", reg="HiraginoSans-W3", num=str, exitnum=str,
               walk=lambda ex, m, mn: f"{ex}番出口 · {m} m · 徒歩約{mn}分", hours=lambda h, d=False: f"{'毎日' if d else '営業'} {h}", sep="・", rng="〜",
               exits=lambda ns: "・".join(ns) + "番出口", or_=" か ", say_or="か"),
    "EN": dict(font="HelveticaNeue-Bold", reg="HelveticaNeue", num=lambda n: EN_NUM[n] if n < 13 else str(n), exitnum=str,
               walk=lambda ex, m, mn: f"Exit {ex} · {m} m · about {mn} min walk", hours=lambda h, d=False: f"Open {'daily ' if d else ''}{h}", sep=", ", rng="–",
               exits=lambda ns: ("Exits " if len(ns) > 1 else "Exit ") + ", ".join(ns), or_=" or ", say_or=" or "),
}
# layout grid (px): caption band at 1465 px above the Instagram bottom zone
LY = dict(photo_y=610, photo_h=790, info_y=990, pick_y=900, note_y=1370, kicker_y=995, sub_y=1070, title_y=1255,
          cover_fade=0.18, pin_t=0.5, plate_h=300)
SUB_Y, SUB_PX = 1465, 52
# Art direction: a starting vocabulary, not a template. area.json "direction" picks a theme AND/OR sets any value
# freely (map colours, veil, camera), with a "why". Different areas should look different when the place calls for it.
THEMES = {
    "paper": {},                                   # map_scene.STYLE: calm light map, brand yellow carries meaning
    "night": {"bg": "#15171C", "park": "#1C2A21", "water": "#15283B", "building": "#23262D", "building_edge": "#2D3139",
              "road": "#30343C", "road_casing": "#15171C", "major": "#3C414B", "major_casing": "#15171C", "foot": "#272B32",
              "rail": "#4A4F58", "campus": "#1C1F25"},
    "ink": {"bg": "#FFFFFF", "park": "#E4EEE0", "water": "#D8E7F1", "building": "#EDEDED", "building_edge": "#DADADA",
            "road": "#FFFFFF", "road_casing": "#C9C9C9", "major": "#FFFFFF", "major_casing": "#A9A9A9", "foot": "#FAFAFA",
            "rail": "#9A9A9A", "campus": "#F3F3F3"},
    "hanji": {"bg": "#EFE6D6", "park": "#D3DEC0", "water": "#B9D0DA", "building": "#E2D6C2", "building_edge": "#D2C4AC",
              "road": "#FBF6EC", "road_casing": "#D6C9B2", "major": "#FFF9EE", "major_casing": "#C9B89B", "foot": "#F6EFE2",
              "rail": "#B3A58E", "campus": "#E8DDCB"},
}


def lum(hx):
    r, g, b = (int(hx.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def direction(cfg):
    d = dict(cfg.get("direction", {}))
    style = {**M.STYLE, **THEMES.get(d.get("theme", "paper"), {}), **d.get("map_colors", {})}
    return {"dark": lum(style["bg"]) < 0.35,"style": style, "veil": float(d.get("cover_veil", 1.0)), "rot": float(d.get("camera_rot", 0.0)),
            "punch": float(d.get("zoom_punch", 1.0)), "glow": d.get("glow_color"), "why": d.get("why", "")}


DEFAULT_SECTION = {"cover": 2.6, "area": 4.2, "branch": 4.0, "chooser": 6.0, "end": 3.0}


GU = {"Jongno": "종로구", "Jung": "중구", "Yongsan": "용산구", "Seongdong": "성동구", "Gwangjin": "광진구", "Dongdaemun": "동대문구",
      "Jungnang": "중랑구", "Seongbuk": "성북구", "Gangbuk": "강북구", "Dobong": "도봉구", "Nowon": "노원구", "Eunpyeong": "은평구",
      "Seodaemun": "서대문구", "Mapo": "마포구", "Yangcheon": "양천구", "Gangseo": "강서구", "Guro": "구로구", "Geumcheon": "금천구",
      "Yeongdeungpo": "영등포구", "Dongjak": "동작구", "Gwanak": "관악구", "Seocho": "서초구", "Gangnam": "강남구", "Songpa": "송파구",
      "Gangdong": "강동구"}


def ko_addr(ko, en):
    """Korean address with its district (taxi drivers expect it); the district comes from the English address"""
    if re.search(r"\S+구\b", ko or ""): return ko
    m = re.search(r"([A-Z][a-z]+)-gu", en or "")
    if not m or m.group(1) not in GU or not (ko or "").startswith("서울"): return ko
    return ko.replace("서울", "서울 " + GU[m.group(1)], 1)


def load(p): return json.load(open(os.path.expanduser(p)))


def ll(o): return (o["lat"], o["lon"])


# ---------------------------------------------------------------- facts
def parse_hours(s):
    m = re.fullmatch(r"\s*(매일\s*)?(\d{1,2}:\d{2})\s*[-–~]\s*(\d{1,2}:\d{2})\s*", s or "")
    if not m: raise SystemExit(f"FAIL: hours not understood: {s!r} (add a parser rule; never guess hours)")
    o, c = m.group(2).zfill(5), m.group(3).zfill(5)
    return {"open": o, "close": c, "daily": bool(m.group(1)), "raw": s}


def facts(cfg):
    db = {b["id"]: b for b in load(cfg["db"])["branches"]}
    osm = os.path.expanduser(cfg["osm"])
    d = json.load(open(osm))
    nodes = {e["id"]: e for e in d["elements"] if e["type"] == "node"}
    st = nodes.get(cfg["station"]["osm_node"])
    if not st: raise SystemExit("FAIL: station node not in the OSM file")
    radius = cfg.get("exit_radius_m", 400)
    exits = {}
    for e in nodes.values():
        t = e.get("tags", {})
        if t.get("railway") == "subway_entrance" and re.fullmatch(r"\d+(-\d+)?", t.get("ref", "")):
            dist = geo.hav(ll(e), ll(st))
            if dist <= radius and (t["ref"] not in exits or dist < exits[t["ref"]]["d"]):
                exits[t["ref"]] = {"id": t["ref"], "lat": e["lat"], "lon": e["lon"], "d": round(dist), "source": f"OSM node {e['id']}"}
    if not exits: raise SystemExit("FAIL: no numbered subway entrances near the station in the OSM file")
    net = geo.Net(osm)
    streets = {}
    for w in d["elements"]:
        if w["type"] == "way" and "highway" in w.get("tags", {}):
            streets.setdefault(w["tags"].get("name", ""), []).extend(n for n in w["nodes"] if n in nodes)
    out = {"station": {"lat": st["lat"], "lon": st["lon"], "source": f"OSM node {st['id']}"}, "exits": exits, "branches": [],
           "osm": osm, "osm_meta": d.get("_meta", {}), "date": cfg["date"]}
    for k, bc in enumerate(cfg["branches"]):
        b = db[bc["id"]]
        if b.get("status", "open") != "open": raise SystemExit(f"FAIL: {bc['id']} status {b.get('status')}")
        ev = b.get("coord_evidence", "")
        if ev.startswith("CONFIRMED"):
            targets, level = [ll(b)], "CONFIRMED (" + ev + ")"
        elif bc.get("street"):
            ids = streets.get(bc["street"], [])
            if not ids: raise SystemExit(f"FAIL: street {bc['street']} not in the OSM file")
            targets = sorted({(nodes[i]["lat"], nodes[i]["lon"]) for i in ids})
            far = max(geo.hav(t, ll(b)) for t in targets)
            if far > 250: raise SystemExit(f"FAIL: {bc['street']} reaches {far:.0f} m from the DB point — not a street-level match")
            level = f"STREET-LEVEL: address on {bc['street']} (coordinate {ev[:40]}); walks measured to all {len(targets)} street nodes"
        else:
            raise SystemExit(f"FAIL: {bc['id']} coordinate is {ev[:30]} — give its 'street' (address street) or verify it")
        walks = {}
        for x in exits.values():
            rs = [net.route(ll(x), t) for t in targets]
            rs = [r for r in rs if r]
            if not rs: continue
            near = min(rs, key=lambda r: r["metres"])
            walks[x["id"]] = {"metres": near["metres"], "max_m": max(r["metres"] for r in rs),
                              "min": geo.minutes(near["metres"]), "min_hi": geo.minutes(max(r["metres"] for r in rs)), "line": near["line"]}
        ex = min(walks, key=lambda e: walks[e]["metres"])
        h = parse_hours(b["hours"])
        out["branches"].append({"id": bc["id"], "g": GLYPH[k], "lat": b["lat"], "lon": b["lon"], "evidence": level,
                                "addr": b["addr"], "addr_ko": b["addr_ko"], "hours": h, "hours_evidence": b.get("hours_evidence", ""),
                                "near_exit": ex, "walk": walks[ex], "walks": {e: {kk: v for kk, v in w.items() if kk != "line"} for e, w in walks.items()}})
    # every exit -> nearest branch (ties within 30 m listed together)
    best = {}
    for x in exits:
        v = sorted((br["walks"][x]["metres"], br["g"]) for br in out["branches"] if x in br["walks"])
        best[x] = [g for m, g in v if m - v[0][0] <= 30]
    out["best"] = best
    bs = out["branches"]
    first = min(b["hours"]["open"] for b in bs); last = max(b["hours"]["close"] for b in bs)
    out["early"] = [b["g"] for b in bs if b["hours"]["open"] == first]
    out["late"] = [b["g"] for b in bs if b["hours"]["close"] == last]
    out["max_min"] = max(b["walk"]["min_hi"] for b in bs)
    return out


def facts_md(f, cfg):
    L = [f"# Facts — {cfg['slug']} ({f['date']})", "", f"Map: {f['osm_meta']}", "",
         "| claim | value | evidence |", "|---|---|---|",
         f"| station | {f['station']['lat']:.6f},{f['station']['lon']:.6f} | {f['station']['source']} |"]
    L += [f"| exit {x['id']} | {x['lat']:.6f},{x['lon']:.6f} ({x['d']} m from station) | {x['source']} |" for x in f["exits"].values()]
    for b in f["branches"]:
        w = b["walk"]
        L += [f"| {b['g']} {b['id']} position | {b['lat']},{b['lon']} | {b['evidence']} |",
              f"| {b['g']} hours | {b['hours']['raw']} | {b['hours_evidence']} |",
              f"| {b['g']} address | {b['addr_ko']} / {b['addr']} | branch database ({cfg['db'].split('/')[-1]}) |",
              f"| {b['g']} partner | {cfg['branches'][GLYPH.index(b['g'])].get('partner') or '—'} | area config (brand-supplied) |",
              f"| {b['g']} nearest exit | Exit {b['near_exit']}: {w['metres']}–{w['max_m']} m, {w['min']}–{w['min_hi']} min | OSM walking network, 1.2 m/s |"]
    L += [f"| exit → nearest | {json.dumps(f['best'])} | computed |", f"| earliest opening | {f['early']} | hours |",
          f"| latest closing | {f['late']} | hours |", f"| max walk from nearest exit | {f['max_min']} min | computed |"]
    pk = load(cfg["pack"]) if cfg.get("pack") else {}
    prices = sorted({pk[l].get("price", "") for l in pk if isinstance(pk[l], dict) and pk[l].get("price")})
    if prices: L += [f"| price line | {' / '.join(prices)} | brand pack: {pk.get('_comment', 'no source given')[:120]} |"]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- texts
def ranges(ns):
    ns = sorted(int(n) for n in ns); out = []; a = p = ns[0]
    for n in ns[1:] + [None]:
        if n is not None and n == p + 1: p = n; continue
        out.append(f"{a}" if a == p else f"{a}–{p}" if p > a + 1 else f"{a}, {p}"); a = p = n
    return out


def words(f, cfg, pack, lang):
    """placeholder values for the brand pack templates (all derived from facts)"""
    A, P = LANG[lang], pack[lang]; c = CODE[lang]
    by = {b["g"]: b for b in f["branches"]}
    name = lambda g: cfg["branches"][GLYPH.index(g)]["name"][lang]
    late_close = by[f["late"][0]]["hours"]["close"]; early_open = by[f["early"][0]]["hours"]["open"]
    w = {"area": cfg["area"][lang], "area_say": cfg.get("area_say", cfg["area"])[lang], "n": A["num"](len(f["branches"])), "n_digit": len(f["branches"]), "max_min": A["num"](f["max_min"]),
         "max_min_digit": f["max_min"], "stn": cfg["station"]["name"][lang], "date": P.get("date_label", f["date"]),
         "early": A["say_or"].join(f["early"]), "late": A["say_or"].join(f["late"]),
         "early_card": A["or_"].join(f"{g} {name(g)}" for g in f["early"]), "late_card": A["or_"].join(f"{g}" if len(f["late"]) > 1 else f"{g} {name(g)}" for g in f["late"]),
         "open": early_open, "close": late_close, "close_say": say_time(c, late_close, "close"),
         "all_close": len(f["branches"]) > 1 and len(f["late"]) == len(f["branches"])}
    near = min(f["branches"], key=lambda b: (b["walk"]["metres"], b["g"]))
    w.update(best_g=near["g"], best_exit=near["near_exit"], best_min_digit=near["walk"]["min"])
    groups = {}
    for x, gs in f["best"].items(): groups.setdefault((A["or_"] if lang == "EN" else A["or_"].strip()).join(gs) if len(gs) > 1 else gs[0], []).append(x)
    def xlab(rs):                                  # "Exit 9" / "Exits 6–8" / "Exits 1, 3" (a range counts as plural)
        return ("Exits " if len(rs) > 1 or "–" in rs[0] else "Exit ") + ", ".join(rs) if lang == "EN" else A["exits"](rs)
    w["exit_rows"] = [] if cfg.get("station_contexts") or len(groups) < 2 else [P["exit_row"].format(exits=", ".join(ranges(xs)), exits_lab=xlab(ranges(xs)), to=to)
                                                 for to, xs in sorted(groups.items(), key=lambda kv: min(int(x) for x in kv[1]))]
    w["every"] = {"TW": "都", "JA": "どちらも" if len(f["branches"]) == 2 else "どこも", "EN": "both" if len(f["branches"]) == 2 else "all"}[lang]
    w["every_cap"] = w["every"][:1].upper() + w["every"][1:]
    w["branches"] = []
    for b in f["branches"]:
        wk = b["walk"]; mn = A["num"](wk["min"]) if wk["min"] == wk["min_hi"] else None
        bc = cfg["branches"][GLYPH.index(b["g"])]
        w["branches"].append({"g": b["g"], "name": name(b["g"]), "name_say": bc.get("say", {}).get(lang, name(b["g"])), "exit": b["near_exit"], "exit_say": A["exitnum"](b["near_exit"]),
                              "min": mn, "min_digit": wk["min"], "min_hi_digit": wk["min_hi"], "min_lo_say": A["num"](wk["min"]), "min_hi_say": A["num"](wk["min_hi"]),
                              "min_phrase": (f"{EN_NUM[wk['min']]} minute" + ("s" if wk["min"] > 1 else "")) if lang == "EN" and wk["min"] < 13 else mn, "metres": wk["metres"], "near": wk["metres"] <= 80 and wk["max_m"] <= 80,
                              "open_say": say_time(c, b["hours"]["open"], "open"), "close_say": say_time(c, b["hours"]["close"], "close"),
                              "open": b["hours"]["open"], "close": b["hours"]["close"], "daily": b["hours"]["daily"]})
    return w


def narration(f, cfg, pack, lang):
    P, w = pack[lang]["voice"], words(f, cfg, pack, lang)
    lines = [P["hook"].format(**w), P["area"].format(**w)]
    for b in w["branches"]:
        key = "branch_near" if b["near"] else "branch" if b["min"] else "branch_range"
        lines.append(P[key].format(**{**w, **b, "name": b["name_say"]}))   # spoken form (e.g. katakana for JA TTS)
    if f["early"] == f["late"]: key = "chooser_one"
    else: key = "chooser_allclose" if w["all_close"] and "chooser_allclose" in P else "chooser"   # "A or B" for the late pick says nothing
    lines.append(P[key].format(**w))
    lines.append(P["end"].format(**w))
    return [re.sub(r"\.\.(?=\s|$)", ".", x) for x in lines]       # "8 p.m." + sentence full stop


ROW_MAX = {"zh-TW": 26, "ja": 28, "en": 56}     # two subtitle lines at 52 px


def split_rows(text, lang):
    """one subtitle per sentence (no dangling "A," fragments); a sentence longer than two lines splits at commas"""
    out = []
    stop = r"(?<=[.!?;])\s+(?=[A-Z0-9\"“])" if lang == "en" else r"(?<=[.!?;])\s+"   # "9 a.m. to 8 p.m." is one sentence
    for sen in [p.strip() for p in re.split(r"(?<=[。！？；])\s*|" + stop, text) if p.strip()]:
        if len(sen) <= ROW_MAX.get(lang, 40): out.append(sen); continue
        cur = ""
        for part in [p for p in re.split(r"(?<=[，、：,:])\s*", sen) if p]:
            if cur and len(cur) + len(part) > ROW_MAX.get(lang, 40): out.append(cur.strip()); cur = ""
            cur += part if lang != "en" or not cur else " " + part
        if cur.strip(): out.append(cur.strip())
    short, mx, sp = (14, ROW_MAX["en"], " ") if lang == "en" else (8, ROW_MAX.get(lang, 26), "")
    merged = []                                   # a very short sentence ("Go A.", "A、安国駅店。") joins its neighbour
    for r in out:
        if merged and (len(merged[-1]) < short or len(r) < short) and len(merged[-1]) + len(r) + len(sp) <= mx:
            merged[-1] = merged[-1] + sp + r
        else: merged.append(r)
    return merged or [text]


# ---------------------------------------------------------------- scene
def sections(f, timing=None):
    n = len(f["branches"])
    if timing:
        st = timing["starts"]; dur = timing["dur"]
        if len(st) != n + 4: raise SystemExit(f"FAIL: timing has {len(st)} sections, page has {n + 4}")
        return st, dur
    d = [DEFAULT_SECTION["cover"], DEFAULT_SECTION["area"]] + [DEFAULT_SECTION["branch"]] * n + [DEFAULT_SECTION["chooser"], DEFAULT_SECTION["end"]]
    st = [round(sum(d[:i]), 3) for i in range(len(d))]
    return st, round(sum(d), 3)


FOOT_MAX, FOOT_MIN = 2.6, 1.4      # seconds of real storefront footage at the end of a branch section


def arrivals(f, cfg, starts, dur):
    """branches with owned arrival footage: the last part of their section cuts from the map into the real storefront
    (match cut: the photo card grows to full frame on the exact first frame of the clip). Voice timing is untouched."""
    vis = os.path.expanduser(cfg.get("visuals", "")); n = len(f["branches"]); out = {}
    if not vis or cfg.get("direction", {}).get("footage") is False: return out
    ends = starts[1:] + [dur]
    for k, b in enumerate(f["branches"]):
        a = SV.pick(vis, b["id"], "arrival_cut")
        if not a or not a.get("source") or not os.path.exists(a["source"]): continue
        t0, t1 = starts[2 + k], ends[2 + k]
        foot = round(min(FOOT_MAX, 0.45 * (t1 - t0)), 2)
        if foot < FOOT_MIN: continue
        out[b["g"]] = {"te": round(t1 - foot, 3), "t1": t1, "asset": a}
    return out


def fit_mpp(pts, w_px, h_px, lo, hi):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(hi, max(lo, (max(xs) - min(xs)) / w_px, (max(ys) - min(ys)) / h_px))


def scene(f, cfg, pack, lang, starts, dur, brand):
    A, Y = LANG[lang], pack[lang]; F, R = A["font"], A["reg"]
    col = brand["colors"]; BRAND, INK, PAPER, MUTED = col["brand"], col["ink"], col["paper"], col.get("muted", "#6B6B6B")
    GREEN = pack.get("exit_color", "#1F8F4E")
    n = len(f["branches"])
    T_AREA = starts[1]; T_B = starts[2:2 + n]; T_PICK = starts[2 + n]; T_END = starts[3 + n]
    slot = {b["g"]: (T_B[i], (T_B + [T_PICK])[i + 1]) for i, b in enumerate(f["branches"])}
    st = f["station"]; P = M.Proj(st["lat"], st["lon"])
    w = words(f, cfg, pack, lang)
    vis = os.path.expanduser(cfg.get("visuals", ""))
    photos = {b["g"]: SV.pick(vis, b["id"], "photo_card") if vis else None for b in f["branches"]}
    AD = direction(cfg)
    ARR = arrivals(f, cfg, starts, dur)
    base = M.base_layers(f["osm"], P, AD["style"])
    lay = []; add = lay.append
    bpts = [P(b["lat"], b["lon"]) for b in f["branches"]]
    xpts = {x: P(*ll(o)) for x, o in f["exits"].items()}
    allp = bpts + list(xpts.values()) + [P(st["lat"], st["lon"])]
    mpp_over = fit_mpp(allp, 760, 640, 0.55, 3.0)
    # coverage glow: streets within ~3 minutes of a branch
    add({"type": "glow", "segs": M.walkshed(geo.Net(f["osm"]), [(b["lat"], b["lon"]) for b in f["branches"]], P, 180), "speed": 160,
         "in": T_AREA + 0.3, "out": T_B[0] + 0.4, "fade": 0.5, "color": BRAND, "width_px": 3, "blob_px": 46, "blob_alpha": 0.16, "line_alpha": 0.3})
    # exit badges, nudged apart (and off the pins) at the overview zoom, leader to the true spot
    GAP = 60.0; pos = {x: [c / mpp_over for c in p] for x, p in xpts.items()}; pins = [[c / mpp_over for c in p] for p in bpts]
    off = {x: [0.0, 0.0] for x in pos}
    for _ in range(40):
        for a in pos:
            ax, ay = pos[a][0] + off[a][0], pos[a][1] + off[a][1]
            for q in [p for p in pos if p != a] + pins:
                bx, by = (pos[q][0] + off[q][0], pos[q][1] + off[q][1]) if isinstance(q, str) else q
                dd = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
                lim = GAP if isinstance(q, str) else GAP + 34
                if dd < lim:
                    ux, uy = ((ax - bx) / dd, (ay - by) / dd) if dd > 1 else (1.0, 0.0)
                    push = ((lim - dd) * (0.5 if isinstance(q, str) else 1.0)) + 0.5
                    off[a][0] += ux * push; off[a][1] += uy * push
    for k, x in enumerate(sorted(xpts, key=lambda s: int(s.split("-")[0]))):
        nud = {"dx": round(off[x][0], 1), "dy": round(-off[x][1], 1)} if abs(off[x][0]) + abs(off[x][1]) > 2 else {}
        add({"type": "badge", "x": xpts[x][0], "y": xpts[x][1], "text": f["exits"][x].get("display_number", x), "in": T_AREA + 0.5 + 0.06 * k, "out": T_END, "fill": GREEN,
             "font": "HelveticaNeue-Bold", "size": 34, **nud})
    sx, sy = P(st["lat"], st["lon"])
    # station label on the side farthest from the exit badges and pins (screen px, y down, relative to the station)
    occ = [((pos[x][0] + off[x][0]) - sx / mpp_over, -((pos[x][1] + off[x][1]) - sy / mpp_over)) for x in pos] + \
          [(q[0] - sx / mpp_over, -(q[1] - sy / mpp_over)) for q in pins]
    side = max([(0, 95), (0, -95), (150, 0), (-150, 0)], key=lambda d: min([((d[0] - a) ** 2 + (d[1] - b) ** 2) ** 0.5 for a, b in occ] or [1e9]))
    add({"type": "label", "x": sx, "y": sy, "dx": side[0], "dy": side[1], "text": cfg["station"]["name"][lang], "size": 32, "font": F, "color": PAPER,
         "bg": GREEN, "in": T_AREA + 0.4, "out": T_B[0] + 0.3, "fade": 0.3})   # branch close-ups pan away: a half-clipped station pill reads as a mistake
    for k, b in enumerate(f["branches"]):
        x, y = bpts[k]; g = b["g"]; nm = w["branches"][k]["name"]
        add({"type": "ring", "x": x, "y": y, "in": T_AREA + LY["pin_t"] + 0.2 * k, "out": T_B[0], "color": BRAND, "r_px": 34, "grow_px": 60})
        add({"type": "pin", "x": x, "y": y, "in": T_AREA + LY["pin_t"] + 0.2 * k, "out": T_END, "glyph": g, "font": "HelveticaNeue-Bold", "r_px": 30})
        if not b["evidence"].startswith("CONFIRMED"):   # street-level position: a slow halo says "around here", not a door
            add({"type": "ring", "x": x, "y": y, "in": T_AREA + LY["pin_t"] + 0.2 * k, "out": T_END, "color": MUTED, "r_px": 44, "grow_px": 26, "period": 2.4, "lw": 4})
        add({"type": "label", "x": x, "y": y, "dy": -62, "text": nm, "size": 30, "font": F, "color": INK, "bg": PAPER,
             "in": T_AREA + LY["pin_t"] + 0.2 + 0.2 * k, "out": T_B[0]})
        add({"type": "label", "x": x, "y": y, "dy": -60, "text": nm, "size": 28, "font": F, "color": INK, "bg": PAPER, "in": T_PICK + 0.4, "out": T_END})
    add({"type": "label", "sx": 540, "sy": LY["note_y"], "text": Y["cover_note"], "size": 30, "font": R, "color": INK, "bg": "#FFFFFFE6",
         "in": T_AREA + 1.2, "out": T_B[0]})
    # one card per branch: static line from its nearest exit, photo only from owned visuals
    cams_b = []
    for k, b in enumerate(f["branches"]):
        g = b["g"]; t0, t1 = slot[g]; wk = b["walk"]; bw = w["branches"][k]
        line = [P(a, c) for a, c in wk["line"]]
        add({"type": "route", "line": line, "draw_in": t0 + 0.5, "draw_out": t0 + 1.0, "color": "#FFB800", "casing": INK, "casing_px": 3,
             "width_px": 12, "in": t0 + 0.5, "out": t1, "fade": 0.3, "walker_px": 0})
        mins = f"{wk['min']}" if wk["min"] == wk["min_hi"] else f"{wk['min']}{A['rng']}{wk['min_hi']}"
        hn = "" if b["hours"]["daily"] else Y["closing_note"]
        partner = cfg["branches"][k].get("partner", "")
        info = [{"text": f"{g}   {bw['name']}", "size": 64, "font": F, "gap": 0.5}]
        info += [{"text": Y["partner"].format(p=partner), "size": 30, "font": R, "color": MUTED, "gap": 0.9}] if partner else [{"text": " ", "size": 10, "gap": 0.6}]
        metres = f"{wk['metres']}" if wk["max_m"] - wk["metres"] < 20 else f"{wk['metres']}{A['rng']}{wk['max_m']}"
        info += [{"text": A["walk"](b["near_exit"], metres, mins), "size": 40, "font": F, "color": INK, "gap": 0.75},
                 {"text": A["hours"](f"{b['hours']['open']}{A['rng']}{b['hours']['close']}", b["hours"]["daily"]) + hn, "size": 36, "font": R, "color": INK, "gap": 0.75},
                 {"text": f"{Y['addr_l']}  {b['addr'] if lang == 'EN' else ko_addr(b['addr_ko'], b['addr'])}", "size": 32 if lang != "EN" else 28, "font": R, "color": MUTED}]
        if lang == "EN":    # a driver needs the Hangul
            info[-1]["gap"] = 0.6
            info.append({"text": ko_addr(b["addr_ko"], b["addr"]) + Y.get("addr_ko_note", ""), "size": 28, "font": "AppleSDGothicNeo-Regular", "color": MUTED})
        arr = ARR.get(g)
        ph = arr["asset"] if arr else photos[g]
        top = LY["photo_y"] if ph else LY["info_y"]
        if ph:
            add({"type": "card", "sx": 60, "sy": top, "w": 960, "h": LY["photo_h"], "rows": [{"text": "", "size": 420, "gap": 0.02}] + info,
                 "accent": BRAND, "accent_w": 0, "pad": 44, "in": t0 + 0.25, "out": t1, "fade": 0.25})
            if arr:     # zoom 0 + centred so the full-frame still IS the clip's first frame
                add({"type": "image", "path": ph["file"], "sx": 84, "sy": top + 24, "w": 912, "h": 400, "radius": 22, "edge_px": 0,
                     "pop": 0.03, "zoom": 0.0, "fx": 0.5, "fy": 0.5, "in": t0 + 0.35, "out": arr["te"] + 0.05, "fade": 0.01,
                     "expand": [arr["te"] - 0.6, arr["te"]]})
            else:
                add({"type": "image", "path": ph["file"], "sx": 84, "sy": top + 24, "w": 912, "h": 400, "radius": 22, "edge_px": 0,
                     "pop": 0.03, "zoom": 0.08, "fx": ph.get("fx", 0.5), "fy": ph.get("fy", 0.4), "in": t0 + 0.35, "out": t1, "fade": 0.25})
        else:
            add({"type": "card", "sx": 60, "sy": top, "w": 960, "h": 380 + 40 * (len(info) - 5), "rows": info, "accent": BRAND, "accent_w": 14, "pad": 44,
                 "in": t0 + 0.25, "out": t1, "fade": 0.25})
        t_lab = arr["te"] - 0.6 if arr else t1      # labels leave before the photo grows into the footage
        add({"type": "label", "sx": 990, "sy": top - 34, "anchor": "r", "text": f"{k + 1:02d} / {n:02d}", "size": 30, "font": "HelveticaNeue-Bold",
             "color": INK, "bg": PAPER, "in": t0 + 0.3, "out": t_lab})     # on its own plate: readable on every map theme
        add({"type": "label", "sx": 90, "sy": top - 34, "anchor": "l", "text": Y["brand_tag"], "size": 28, "font": F, "color": INK, "bg": BRAND,
             "in": t0 + 0.3, "out": t_lab})
        # camera: exit + branch (+ the walk) in the free map area above the card
        pts = line + [bpts[k], xpts[b.get("exit_key", b["near_exit"])]]
        free_h = (top - 140) * 0.8
        mpp = fit_mpp(pts, 820, free_h, 0.35, 1.2)
        cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2; cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        cy -= (960 - (140 + (top - 140) / 2)) * mpp          # world y grows north: shift the centre south
        cams_b.append((t0, t1, cx, cy, mpp))
    # which one is for you (computed from hours + exits)
    rows = [{"text": Y["pick_t"], "size": 58, "font": F, "gap": 1.0}]
    picks = [Y["pick_early"].format(**w)]
    if f["early"] != f["late"]: picks.append(Y["pick_allclose" if w["all_close"] and "pick_allclose" in Y else "pick_late"].format(**w))
    picks += w["exit_rows"]
    rows += [{"text": p, "size": fit_px(p, 46 if lang != "EN" else 42, 860), "font": F if i < 2 else R, "color": INK, "gap": 0.7} for i, p in enumerate(picks)]
    pick_h = 176 + 72 * len(picks)
    pick_y = min(LY["pick_y"], SUB_Y - 85 - pick_h)      # a long chooser grows upward, never into the subtitle band
    add({"type": "card", "sx": 60, "sy": pick_y, "w": 960, "h": pick_h, "rows": rows, "accent": BRAND, "accent_w": 14, "pad": 46,
         "in": T_PICK + 0.2, "out": T_END, "fade": 0.3})
    add({"type": "label", "sx": 990, "sy": pick_y - 34, "anchor": "r", "text": Y["shot"], "size": 30, "font": F, "color": INK, "bg": BRAND,
         "in": T_PICK + 0.8, "out": T_END})
    # end card
    E = T_END; ec = brand.get("end_card", {})
    add({"type": "rect", "sx": 0, "sy": 0, "w": 1080, "h": 1920, "fill": BRAND + "FF", "in": E, "fade": 0.4})
    add({"type": "label", "sx": 540, "sy": 520, "text": Y["save"].format(**w), "size": 50 if lang != "EN" else 44, "font": F, "color": INK, "in": E + 0.2, "shadow": False})
    add({"type": "label", "sx": 540, "sy": 700, "text": ec.get("wordmark", brand["name"]), "size": 130, "font": "HelveticaNeue-Bold", "color": INK, "in": E + 0.3, "shadow": False})
    add({"type": "label", "sx": 540, "sy": 880, "text": Y["value"].format(**w), "size": 48 if lang != "EN" else 38, "font": F, "color": INK, "in": E + 0.45, "shadow": False})
    if Y.get("price"):
        add({"type": "label", "sx": 540, "sy": 990, "text": Y["price"], "size": 58, "font": F, "color": INK, "bg": PAPER, "in": E + 0.6, "shadow": False})
    add({"type": "label", "sx": 540, "sy": 1300, "text": pack["url"], "size": 56, "font": "HelveticaNeue-Bold", "color": BRAND, "bg": INK, "in": E + 0.8})
    add({"type": "label", "sx": 540, "sy": 1560, "text": Y["note"].format(**w), "size": 26, "font": R, "color": INK, "in": E + 0.4})
    # cover: an owned photo when there is one, else the map itself under a dark veil (titles are editable CapCut text)
    cov = next((SV.pick(vis, b["id"], "end_card") for b in f["branches"] if vis and SV.pick(vis, b["id"], "end_card")), None)
    fade = LY["cover_fade"]
    if cov:
        cover = [{"type": "image", "path": cov["file"], "sx": 0, "sy": 0, "w": 1080, "h": 1920, "radius": 0, "edge_px": 0, "pop": 0.0,
                  "zoom": 0.10, "fx": 0.5, "fy": 0.45, "in": -0.6, "out": T_AREA + fade, "fade": fade},
                 {"type": "gradient", "sy": 760, "h": 1160, "top": "#14141400", "bottom": "#141414F4", "in": -0.6, "out": T_AREA + fade, "fade": fade},
                 # small kicker/promise lines need a calm ground on a busy street photo: a dark strip that sits on the plate
                 {"type": "rect", "sx": 60, "sy": LY["kicker_y"] - 50, "w": 960, "h": LY["title_y"] - LY["plate_h"] / 2 - LY["kicker_y"] + 50,
                  "fill": "#141414D9", "in": -0.6, "out": T_AREA + fade, "fade": fade}]
    else:
        va = lambda a: f"{max(0, min(255, round(a * AD['veil']))):02X}"
        cover = [{"type": "gradient", "sy": 0, "h": 1920, "top": "#141414" + va(0x66), "bottom": "#141414" + va(0xF0), "in": -0.6, "out": T_AREA + fade, "fade": fade}]
        for k, b in enumerate(f["branches"]):   # the branches already glow through the veil: the cover is the map itself
            cover.append({"type": "ring", "x": bpts[k][0], "y": bpts[k][1], "in": 0.2 + 0.3 * k, "out": T_AREA + fade, "color": BRAND, "r_px": 30, "grow_px": 70})
            cover.append({"type": "pin", "x": bpts[k][0], "y": bpts[k][1], "in": 0.2 + 0.3 * k, "out": T_AREA + fade, "fade": fade, "glyph": b["g"], "font": "HelveticaNeue-Bold", "r_px": 30})
            cover.append({"type": "label", "x": bpts[k][0], "y": bpts[k][1], "dy": -62, "text": w["branches"][k]["name"], "size": 30, "font": F, "color": INK,
                          "bg": PAPER, "in": 0.4 + 0.3 * k, "out": T_AREA + fade, "fade": fade})
    cover.append({"type": "rect", "sx": 60, "sy": LY["title_y"] - LY["plate_h"] / 2, "w": 960, "h": LY["plate_h"], "fill": BRAND + "FF",
                  "in": -0.6, "out": T_AREA + fade, "fade": fade})        # title plate: the title (editable text) sits on it in ink
    cover.append({"type": "label", "sx": 540, "sy": 150, "text": ec.get("wordmark", brand["name"]), "size": 54, "font": "HelveticaNeue-Bold",
                  "color": INK, "bg": BRAND, "in": -0.6, "out": T_AREA + fade, "fade": fade})
    pre = [{"type": "gradient", "sy": 0, "h": 520, "top": AD["style"]["bg"] + "F0", "bottom": AD["style"]["bg"] + "00", "in": 0, "fade": 0}]
    post = [{"type": "label", "sx": 1040, "sy": 1890, "anchor": "r", "text": M.CREDIT, "size": 20, "font": "HelveticaNeue", "color": "#8A857BFF",
             "in": 0 if not cov else T_AREA + 0.2, "fade": 0.2}]
    # cameras in projected (Web Mercator) metres, the renderer's own units
    ox = (min(p[0] for p in allp) + max(p[0] for p in allp)) / 2; oy = (min(p[1] for p in allp) + max(p[1] for p in allp)) / 2
    c = lambda t, x, y, m, e="inout", r=0.0: {"t": t, "x": round(x, 2), "y": round(y, 2), "mpp": round(m, 4), "ease": e, "rot": r}
    cy0 = oy - 380 * mpp_over * 1.7          # cover: pins in the upper half, the lower half stays free for the titles
    cams = [c(0, ox, cy0, mpp_over * 1.7, "out"), c(T_AREA, ox, cy0, mpp_over * 1.6), c(T_AREA + 1.6, ox, oy, mpp_over * 1.05),
            c(T_B[0] - 0.3, ox, oy, mpp_over, "linear")]
    for t0, t1, cx, cy, m in cams_b:
        cams += [c(t0 + 0.6, cx, cy, m * 1.05 / AD["punch"], "inout", AD["rot"]), c(t1 - 0.1, cx, cy, m / AD["punch"], "linear", AD["rot"])]
    pm = fit_mpp(allp, 900, 640, 0.5, 3.0)
    py = oy - (960 - 470) * pm
    cams += [c(T_PICK + 0.6, ox, py, pm * 1.03), c(T_END, ox, py, pm, "linear"), c(dur, ox, py, pm * 0.98, "linear")]
    order = {"glow": 0, "route": 1, "badge": 2, "ring": 2, "pin": 3, "label": 3, "card": 4, "image": 5, "rect": 6}
    lay.sort(key=lambda o: 7 if (o["type"] == "label" and "sx" in o) else order.get(o["type"], 3))
    return {"w": 1080, "h": 1920, "fps": 30, "dur": dur, "bg": AD["style"]["bg"], "camera": cams, "layers": pre + base + lay + cover + post}


def wrap_balanced(text, lang, px=None, max_w=800):
    """a subtitle wider than max_w gets ONE line break where the two lines are most even, preferring a break after
    punctuation (CJK) or at a space (Latin) — never an orphan like "吧！" on its own line"""
    px = px or SUB_PX
    if "\n" in text or K.text_w(text, px) <= max_w: return text
    if lang == "en":
        cand = [i for i, ch in enumerate(text) if ch == " "]
        cut = lambda i: (text[:i], text[i + 1:])
    else:
        cand = list(range(2, len(text) - 2))
        cut = lambda i: (text[:i], text[i:])
    punct = set("，、。！？：；,.!?:;")
    def cost(i):
        a, b = cut(i); w = max(K.text_w(a, px), K.text_w(b, px))
        return w * (0.72 if a and a[-1] in punct else 1.0) * (2.0 if w > max_w else 1.0)   # both lines must fit
    if not cand: return text
    a, b = cut(min(cand, key=cost))
    return a.rstrip() + "\n" + b.lstrip()


def pr_dur(src): return src["durationUs"] / 1e6


def fit_px(text, px, max_w=800):
    """largest size <= px at which every line of the text fits max_w (keeps long area names on their lines)"""
    w = max(K.text_w(l, px) for l in text.split("\n"))
    return px if w <= max_w else int(px * max_w / w)


def spec(f, cfg, pack, lang, mp4, starts, dur, brand):
    Y = pack[lang]; w = words(f, cfg, pack, lang); n = len(f["branches"])
    INK, PAPER, BRAND = brand["colors"]["ink"], brand["colors"]["paper"], brand["colors"]["brand"]
    DK = direction(cfg)["dark"]
    names = ["cover", "overview"] + ["branch"] * n + ["chooser", "end"]
    beats = ["hook", "orient"] + [f"profile {b['g']}" for b in f["branches"]] + ["decide", "save + book"]
    ends = starts[1:] + [dur]
    shots = [{"src": a, "dur": round(z - a, 3), "speed": 1.0, "file": 0, "volume": 0.0, "role": r, "beat": bt, "id": f"{i}-{r}",
              "intent": {"cover": "what this page is and why save it", "overview": "every branch of the area at a glance",
                         "branch": "branch card: exit + real walk, hours, address", "chooser": "which branch fits your plan (computed)",
                         "end": "save prompt, value, url"}[r]}
             for i, (a, z, r, bt) in enumerate(zip(starts, ends, names, beats))]
    # real storefront footage: the tail of a branch section plays the owned clip (match cut from the growing photo)
    srcs = [{"path": os.path.abspath(mp4), "durationUs": round(dur * 1e6), "width": 1080, "height": 1920}]
    ARR = arrivals(f, cfg, starts, dur); foot_texts, foot_gfx = [], []
    gdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(mp4))), "graphics", os.path.splitext(os.path.basename(mp4))[0])
    for k, b in reversed(list(enumerate(f["branches"]))):
        arr = ARR.get(b["g"])
        if not arr: continue
        a = arr["asset"]; i = 2 + k
        if a["source"] not in [x["path"] for x in srcs]:
            pr = json.loads(subprocess.run([f"{HERE}/bin/probe_media", a["source"]], capture_output=True, text=True).stdout)
            srcs.append({"path": a["source"], "durationUs": pr["durationUs"], "width": pr["width"], "height": pr["height"]})
        fi = [x["path"] for x in srcs].index(a["source"])
        foot = round(arr["t1"] - arr["te"], 3)
        src0 = min(a["src_t"], pr_dur(srcs[fi]) - foot - 0.05)
        shots[i]["dur"] = round(arr["te"] - shots[i]["src"], 3)
        shots.insert(i + 1, {"src": round(src0, 3), "dur": foot, "speed": 1.0, "file": fi, "volume": 0.12, "role": "arrival",
                             "beat": f"arrive {b['g']}", "id": f"{i}-arrival", "intent": "recognise the real storefront (owned footage, sign verified)",
                             "design": "match cut: the map photo card grows to full frame on this exact frame"})
        nm = w["branches"][k]["name"]
        # the sign is the subject of the shot (top of frame): the name sits low, above the subtitle band, as ink on a
        # brand plate (PNG graphic, exact everywhere) — the words stay an editable text
        lab = f"{b['g']}  {nm}"; px = fit_px(lab, 64, 760); pw = K.text_w(lab, px) + 96; ny = SUB_Y - 200
        # a soft dark ground from the plate down keeps the white subtitles readable on bright storefront footage
        png = K.render(gdir, f"arrival_{b['g']}", K.scrim(top=ny - 20, height=1920 - ny + 20, strength="B3", down=False) + [{"t": "rect", "x": 540 - pw / 2 + 6, "y": ny - 56 + 8, "w": pw, "h": 112, "r": 56, "fill": "#00000059"}]
                       + K.chip(540 - pw / 2, ny, pw, 112, BRAND))
        at = round(arr["te"] + 0.12, 3)
        foot_gfx.append({"png": png, "at": at, "dur": round(foot - 0.2, 3), "glayer": 0})
        foot_texts.append(dict(K.T(lab, 540, ny, px, color=INK, layer=2), at=at, dur=round(foot - 0.2, 3), layout="fixed"))
    T_AREA, T_END = starts[1], starts[3 + n]
    big = 92 if lang != "EN" else 70
    texts = [dict(K.T(cfg["kicker"] + " · " + Y["kicker_date"], 540, LY["kicker_y"], 34, color=PAPER, layer=2, shadow=True), at=0.15, dur=T_AREA - 0.25, layout="fixed"),
             dict(K.T(Y["title"].format(**w), 540, LY["title_y"], fit_px(Y["title"].format(**w), big, 740), color=INK, layer=2), at=0.0, dur=T_AREA - 0.1, layout="fixed"),
             dict(K.T(Y["sub"].format(**w), 540, LY["sub_y"], fit_px(Y["sub"].format(**w), 46), color=PAPER, layer=2, shadow=True), at=0.35, dur=T_AREA - 0.45, layout="fixed"),
             dict(K.T(Y["area_head"].format(**w), 540, 300, fit_px(Y["area_head"].format(**w), 70 if lang != "EN" else 62), color=PAPER if DK else INK, layer=2,
                      **({"stroke": {"color": "#000000", "width": 0.06}, "shadow": {"color": "#000000", "alpha": 0.6, "blur": 0.7, "dist": 3.0}} if DK else {})),
                  at=T_AREA + 0.3, dur=starts[2] - T_AREA - 0.4, layout="fixed"),
             dict(K.T(Y["cta"], 540, 1180, 64, color=INK, layer=2), at=T_END + 0.9, dur=round(dur - T_END - 0.95, 3), layout="fixed")]
    ON_DARK = {"color": PAPER, "stroke": {"color": "#000000", "width": 0.08}, "shadow": {"color": "#000000", "alpha": 0.6, "blur": 0.7, "dist": 3.0}}
    stl = {**K.T("x", 540, SUB_Y, SUB_PX, color=INK, layer=3), **(ON_DARK if DK else {})}   # dark map: white subtitles all the way
    texts += foot_texts
    # sound design (optional, per area): functional UI sounds tied to what moves; the area picks which ones, or none
    snd = cfg.get("sound", {}); fx = None
    if snd.get("sfx"):
        man = SFX.load(snd["sfx"]); use = set(snd.get("cues", ["pop", "tick", "whoosh", "chime"]))
        cues = [("pop", T_AREA + LY["pin_t"] + 0.2 * k) for k in range(n)]
        cues += [("tick", starts[2 + k] + 0.25) for k in range(n)] + [("whoosh", x["te"]) for x in ARR.values()]
        cues += [("tick", starts[2 + n] + 0.2), ("chime", T_END + 0.2)]
        fx = SFX.hits(man, [c for c in cues if c[0] in use], snd.get("sfx_volume", 0.3))
    return {"sources": srcs, **({"sfx": fx} if fx else {}),
            "max_sec": 35, "lang": CODE[lang], "graphics": foot_gfx, "texts": texts, "shots": shots, "mode": "area-discovery",
            "font": brand["fonts"][CODE[lang]],
            "why": {"cta": "end card: the CTA is meant to be where the eye goes"},
            "subtitle_style": {**{k: v for k, v in stl.items() if k != "text"},
                               "by_time": [{"from": a, "to": z, "set": {"color": PAPER, "stroke": {"color": "#000000", "width": 0.08},
                                                                      "shadow": {"color": "#000000", "alpha": 0.6, "blur": 0.7, "dist": 3.0}}}
                                           for a, z in [(0, T_AREA)] + [(x["te"], x["t1"]) for x in ARR.values()]]},
            "design_overrides": {"map": "information graphics rendered from data (OSM + booking page), credit on screen",
                                 "pacing": "editorial: one idea per section, motion inside the map; section lengths follow the measured voice",
                                 "focus": "end card CTA sits on the focal point on purpose",
                                 "cover": "magazine cover: title text on a dark veil is the point of a cover",
                                 "space": "the map is the picture: open map around the pins is orientation, not dead space"}}


# ---------------------------------------------------------------- pipeline
class Log:
    def __init__(self, path, tag): self.path, self.tag = path, tag
    def step(self, name, fn, *a, **k):
        t = time.time(); r = fn(*a, **k)
        with open(self.path, "a") as fh:
            fh.write(json.dumps({"tag": self.tag, "step": name, "sec": round(time.time() - t, 2), "at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False) + "\n")
        return r


def sh(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"FAIL: {' '.join(map(str, cmd[:3]))}…\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    return r.stdout


def screen_texts(f, cfg, pack, lang, brand):
    """every string a viewer will read (map labels, cards, chooser, end card, CapCut titles) — no rendering"""
    st, dur = sections(f)
    sc = scene(f, cfg, pack, lang, st, dur, brand)
    out = []
    for L in sc["layers"]:
        if L.get("text"): out.append(L["text"])
        for r in L.get("rows", []):
            if r.get("text", "").strip(): out.append(r["text"])
    out += [t["text"] for t in spec(f, cfg, pack, lang, "x.mp4", st, dur, brand)["texts"]]
    seen = []
    for t in out:
        if t not in seen and t != M.CREDIT: seen.append(t)
    return seen


def copy_hash(lines, screen): return hashlib.sha1(json.dumps([lines, screen], ensure_ascii=False).encode()).hexdigest()[:12]


def banned_hits(pack, lang, strings):
    bad = pack.get("banned", {}).get(lang, []) + pack.get("banned", {}).get("all", [])
    return sorted({b for b in bad for t in strings if b.lower() in t.lower()})


def copy_packet(f, cfg, pack, lang, brand, lines):
    """the pre-TTS review packet: what will be SAID and SHOWN, next to the facts it must match"""
    scr = screen_texts(f, cfg, pack, lang, brand)
    facts_rows = [f"- {b['g']} {cfg['branches'][GLYPH.index(b['g'])]['name'][lang]}: Exit {b['near_exit']}, {b['walk']['metres']}–{b['walk']['max_m']} m, "
                  f"{b['walk']['min']}–{b['walk']['min_hi']} min, hours {b['hours']['raw']} ({'daily' if b['hours']['daily'] else 'closing days unknown'})"
                  for b in f["branches"]]
    if pack[lang].get("price"): facts_rows.append(f"- price line: {pack[lang]['price']} (source: {pack.get('_comment', 'none given')[:100]})")
    md = [f"# Copy review — {cfg['slug']} {lang} (hash {copy_hash(lines, scr)})", "",
          "Check BEFORE the voice is made: native naturalness, brand voice, facts, numbers/units/times, banned words,",
          "consistency between what is said and what is shown, line length. Verdict via `area_guide.py copyok`.", "",
          "## Facts", *facts_rows, "", "## Spoken (one TTS take)", *[f"{i + 1}. {t}" for i, t in enumerate(lines)], "",
          "## On screen", *[f"- {t}".replace("\n", " / ") for t in scr], ""]
    hits = banned_hits(pack, lang, lines + scr)
    if hits: md += ["## AUTOMATIC FAIL — banned words", *[f"- {h}" for h in hits], ""]
    return "\n".join(md), copy_hash(lines, scr), hits


BUDGET = {"builds": 8, "machine_s": 1800, "reviews": 4}
GAIN = 0.3


def score_add(proj, tag, overall, source="independent agent", lang="all", note=""):
    """log one independent review score (1-10) for a build tag"""
    rec = {"tag": tag, "lang": lang, "overall": float(overall), "source": source, "note": note, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
    os.makedirs(f"{proj}/area", exist_ok=True)
    with open(f"{proj}/area/reviews.jsonl", "a") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def decide(rounds, builds, machine_s, reviews, defect_removed=False):
    """Adaptive iteration (references/review.md): continue while a round gains >= GAIN or removes a defect,
    stop on a two-round plateau or when the budget is used up. rounds = review scores in build order."""
    if builds >= BUDGET["builds"] or machine_s >= BUDGET["machine_s"] or reviews >= BUDGET["reviews"]:
        return "stop", "budget used up"
    if len(rounds) < 2: return "continue", "first rounds are always allowed"
    gains = [b - a for a, b in zip(rounds, rounds[1:])]
    if len(gains) >= 2 and all(g < GAIN for g in gains[-2:]) and not defect_removed:
        return "stop", f"plateau: last two rounds gained {gains[-2]:+.1f}, {gains[-1]:+.1f}"
    return "continue", f"last round gained {gains[-1]:+.1f}"


def status(proj):
    m = [json.loads(l) for l in open(f"{proj}/area/metrics.jsonl")] if os.path.exists(f"{proj}/area/metrics.jsonl") else []
    r = [json.loads(l) for l in open(f"{proj}/area/reviews.jsonl")] if os.path.exists(f"{proj}/area/reviews.jsonl") else []
    tags = []
    for x in m:
        if x["step"].startswith("build") and x["tag"] not in tags: tags.append(x["tag"])
    machine = sum(x["sec"] for x in m)
    by = {}
    for x in r: by.setdefault(x["tag"], []).append(x["overall"])
    rounds = [sum(by[t]) / len(by[t]) for t in tags if t in by]
    print(f"builds {len(tags)}/{BUDGET['builds']} · machine {machine / 60:.1f}/{BUDGET['machine_s'] / 60:.0f} min · reviews {len(by)}/{BUDGET['reviews']}")
    for t in tags: print(f"  {t:6} score {sum(by[t]) / len(by[t]):.1f}" if t in by else f"  {t:6} (not reviewed)")
    d, why = decide(rounds, len(tags), machine, len(by))
    print(f"decision: {d.upper()} — {why}")
    return d


def main():
    a = sys.argv[1:]
    if a[:1] == ["status"] and len(a) == 2: status(os.path.abspath(os.path.expanduser(a[1]))); return
    if a[:1] == ["score"] and len(a) >= 4:
        opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
        print(score_add(os.path.abspath(os.path.expanduser(a[1])), opt("--tag"), opt("--overall"), opt("--source", "independent agent"),
                        opt("--lang", "all"), opt("--note", ""))); return
    if len(a) < 3: sys.exit(__doc__)
    cmd, cfg_p, proj = a[0], a[1], os.path.abspath(os.path.expanduser(a[2]))
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    cfg = load(cfg_p); pack = load(cfg["pack"]); brand = load(cfg["brand"])
    tag = opt("--tag", "t1"); vt = opt("--voice", tag)   # --voice: reuse the voice of an earlier tag for a corrective rebuild
    langs = [opt("--lang")] if opt("--lang") else cfg.get("langs", ["TW", "JA", "EN"])
    for d in ("area", "voice", "render", "specs", "review"): os.makedirs(f"{proj}/{d}", exist_ok=True)
    log = Log(f"{proj}/area/metrics.jsonl", tag)
    # files derived from a voice take (rows, timing, plan) carry the build tag when the take is reused, so a rebuild
    # with new rules never overwrites what an earlier version was built from
    dstem = lambda L: f"{proj}/voice/{L}_{vt}" + (f".{tag}" if tag != vt else "")
    fp = f"{proj}/area/facts.json"

    def do_facts():
        f = facts(cfg); json.dump(f, open(fp, "w"), ensure_ascii=False, indent=1)
        open(f"{proj}/area/facts.md", "w").write(facts_md(f, cfg)); return f

    def do_texts(f):
        for L in langs:
            stem = f"{proj}/voice/{L}_{vt}"
            lines = narration(f, cfg, pack, L)
            if os.path.exists(stem + ".narration.json") and json.load(open(stem + ".narration.json"))["lines"] != [
                    {"shots": [i, i], "text": t, "lead": 0.15} for i, t in enumerate(lines)]:
                raise SystemExit(f"FAIL: {stem}.narration.json exists with other text (the voice was made from it) — use a new --tag")
            json.dump({"lang": CODE[L], "lines": [{"shots": [i, i], "text": t, "lead": 0.15} for i, t in enumerate(lines)]},
                      open(stem + ".narration.json", "w"), ensure_ascii=False, indent=1)
            rows = [r for t in lines for r in split_rows(t, CODE[L])]
            json.dump([{"start": 0, "end": 0, "text": r} for r in rows], open(dstem(L) + ".rows.json", "w"), ensure_ascii=False, indent=1)
            open(dstem(L) + ".txt", "w").write("\n".join(rows) + "\n")
            open(stem + ".tts_line.txt", "w").write(" ".join(lines) + "\n")   # one line for the TTS panel (multi-line typing jumbles)
            md, h, hits = copy_packet(f, cfg, pack, L, brand, lines)
            open(dstem(L) + ".copy_review.md", "w").write(md)
            if hits: raise SystemExit(f"FAIL: banned words in {L} copy: {', '.join(hits)}")

    def do_scene(f, L, render=True):
        tp = dstem(L) + ".timing.json"
        starts, dur = sections(f, load(tp) if os.path.exists(tp) else None)
        sc = scene(f, cfg, pack, L, starts, dur, brand)
        mp4 = f"{proj}/render/{L}_{tag}_map.mp4"
        if "--stills" in a: print(M.stills(sc, [s + 1.2 for s in starts], f"{proj}/review/{tag}_{L}_still")); return
        if render: M.render(sc, mp4)
        sp = spec(f, cfg, pack, L, mp4, starts, dur, brand)
        json.dump(sp, open(f"{proj}/specs/{L}_{tag}.json", "w"), ensure_ascii=False, indent=1)
        return sp

    if cmd == "facts": f = log.step("facts", do_facts); print(open(f"{proj}/area/facts.md").read()); return
    f = load(fp) if os.path.exists(fp) and cmd != "run" else log.step("facts", do_facts)
    if cmd == "texts": log.step("texts", do_texts, f); [print(L, open(f"{proj}/voice/{L}_{vt}.tts_line.txt").read().strip()) for L in langs]; return
    if cmd == "scene":
        for L in langs: log.step(f"scene {L}", do_scene, f, L, "--no-render" not in a)
        return
    if cmd == "copyok":
        for L in langs:
            lines = narration(f, cfg, pack, L); h = copy_hash(lines, screen_texts(f, cfg, pack, L, brand))
            rec = {"verdict": opt("--verdict", "pass"), "by": opt("--by", "independent reviewer"), "notes": opt("--notes", ""), "hash": h,
                   "at": time.strftime("%Y-%m-%d %H:%M:%S")}
            json.dump(rec, open(f"{proj}/voice/{L}_{vt}.copy_ok.json", "w"), ensure_ascii=False, indent=1); print(L, rec)
        return
    if cmd != "run": sys.exit(__doc__)
    log.step("texts", do_texts, f)
    import studio_config
    sc = studio_config.load()
    S, drafts = HERE, os.path.expanduser(cfg.get("drafts", sc["drafts"]))
    def copy_ok(L):
        if os.path.exists(f"{proj}/voice/{L}_{vt}.vrew.wav"): return True      # take already recorded (reviewed or legacy)
        okp = f"{proj}/voice/{L}_{vt}.copy_ok.json"
        if not os.path.exists(okp): return False
        ok = load(okp); lines = narration(f, cfg, pack, L)
        return ok.get("verdict") == "pass" and ok.get("hash") == copy_hash(lines, screen_texts(f, cfg, pack, L, brand))
    unreviewed = [L for L in langs if not copy_ok(L)]
    if unreviewed:
        print("NEEDS COPY REVIEW (before any TTS):", ", ".join(f"voice/{L}_{vt}.copy_review.md" for L in unreviewed),
              "→ independent native-level review, then: area_guide.py copyok <area.json> <project> --tag", vt, "--lang L --verdict pass --by <reviewer>")
        sys.exit(4)
    missing = [L for L in langs if not (os.path.exists(f"{proj}/voice/{L}_{vt}.vrew.wav") and os.path.exists(f"{proj}/voice/{L}_{vt}.vrew.srt"))]
    if missing:
        print("NEEDS VOICE:", ", ".join(f"voice/{L}_{vt}.vrew.wav + .vrew.srt (text: voice/{L}_{vt}.tts_line.txt)" for L in missing)); sys.exit(3)
    for L in langs:
        v = f"{proj}/voice/{L}_{vt}"; d = dstem(L); c = CODE[L]; name = f"{cfg['draft_prefix']}_{L}_discovery_{tag}_{cfg['date'].replace('-', '')}"
        if not os.path.exists(d + ".vrew.rows.srt"):
            log.step(f"srt_split {L}", sh, "python3", "-I", f"{S}/srt_split.py", v + ".vrew.srt", d + ".rows.json", v + ".vrew.wav", d + ".vrew.rows.srt")
        if not os.path.exists(d + ".timing.json"):
            log.step(f"voice_timing {L}", sh, "python3", "-I", f"{S}/voice_timing.py", v + ".narration.json", d + ".vrew.rows.srt", d + ".timing.json",
                     "--first-min", "2.4", "--rows-out", d + ".plan.json", *(["--hold", cfg["hold"]] if cfg.get("hold") else []))
        log.step(f"scene {L}", do_scene, f, L, True)
        sp = f"{proj}/specs/{L}_{tag}"
        for p in (sp + "_voice.json", sp + "_final.json"):
            if os.path.exists(p): raise SystemExit(f"FAIL: {p} exists — use a new --tag")
        log.step(f"voice_fit {L}", sh, "python3", "-I", f"{S}/voice_fit.py", sp + ".json", d + ".plan.json", v + ".vrew.wav", sp + "_voice.json",
                 "--srt", d + ".plan.srt", "--lang", c)
        log.step(f"place {L}", sh, "python3", "-I", f"{S}/voice_timing.py", "--place", sp + "_voice.json", d + ".timing.json", sp + "_final.json")
        fin = load(sp + "_final.json")                       # voice volume: voice_fit.auto_gain from the measured take
        t_end = load(d + ".timing.json")["starts"][-1]       # end card: its own words, no subtitle repeating them
        fin["texts"] = [x for x in fin["texts"] if x.get("layout") == "fixed" or x.get("at", 0) < t_end - 0.05]
        for x in fin["texts"]:                               # long subtitles: one balanced break, clear of the IG buttons
            if x.get("layout") != "fixed": x["text"] = wrap_balanced(x["text"], c)
        json.dump(fin, open(sp + "_final.json", "w"), ensure_ascii=False, indent=1)
        log.step(f"build {L}", sh, "python3", "-I", f"{S}/build.py", f"{drafts}/{cfg.get('base', sc['base_draft'])}", f"{drafts}/{name}", sp + "_final.json")
        log.step(f"check {L}", sh, "python3", "-I", f"{S}/check.py", f"{drafts}/{name}")
        log.step(f"qa {L}", subprocess.run, ["python3", "-I", f"{S}/qa.py", f"{drafts}/{name}", c, "--no-loop", "--spec", sp + "_final.json"], capture_output=True)
        qa = os.path.join(sc["qa"], name, "report.md")
        bad = [l for l in open(qa) if l.startswith("| FAIL") or l.startswith("| WARN")] if os.path.exists(qa) else ["no QA report"]
        print(f"== {L} {name}: {sum(l.startswith('| FAIL') for l in bad)} FAIL, {sum(l.startswith('| WARN') for l in bad)} WARN")
        for l in bad: print("  ", l.strip()[:200])
        if "--preview" in a:
            out = os.path.expanduser(f"{cfg.get('output', proj + '/output')}")
            os.makedirs(out, exist_ok=True)
            log.step(f"preview {L}", sh, "python3", "-I", f"{S}/preview.py", f"{drafts}/{name}", f"{out}/{name}_studio_render.mp4",
                     "--fps", "30", "--width", "1080", "--strip", f"{out}/{name}_strip.jpg")


if __name__ == "__main__":
    main()
