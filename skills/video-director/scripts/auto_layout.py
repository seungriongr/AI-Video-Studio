"""Composition auto-layout: move texts (vertically) to calm, readable places, using what qa.py measured on the real frames.
usage: python3 -I auto_layout.py <spec.json> <built_draft_dir> <out_spec.json>
       (run qa.py on the draft first: it needs <scratch>/qa/<draft>/render.json)
Per rendered frame it scores a text box by: attention heat under it (eye-catching area), faces, readable signs (OCR),
other overlays, Instagram UI zones, canvas edges, and distance from the designer's original position.
- subtitles (layer 0): ONE home position for the whole video (consistency is part of good typography); a shot gets an
  exception only when home collides there (face / sign / overlay / focus) and an alternative is clearly better;
- titles (scale >= 1.0) and glyph arrows: best position each;
- route cards (3+ lines) and small corner tags stay where the designer put them.
Semantic: a text naming a visible sign stays near it (not on it); an arrival title stays near the destination;
arrows keep their turn height. Balance: no pile-up of overlays in one third. "layout": "fixed" or "why" = never moved.
Moves only when the score improves clearly. Writes <out_spec> + <out_spec>.layout.md (what moved and why)."""
import runpy, copy, json, os, re, sys
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

spec_p, draft, out_p = (os.path.abspath(x) for x in sys.argv[1:4])
if os.path.exists(out_p): sys.exit(f"refusing: {out_p} exists")
name = os.path.basename(draft.rstrip("/"))
rep = json.load(open(os.path.join(C["qa"], name, "render.json")))
spec = json.load(open(spec_p)); j = json.load(open(os.path.join(draft, "draft_info.json")))
US = 1e6
by = {m["id"]: m for l in j["materials"].values() if isinstance(l, list) for m in l if isinstance(m, dict) and "id" in m}
segs = []                                    # text segments in the draft: id, text, t0, t1
for t in j["tracks"]:
    if t["type"] != "text": continue
    for s in t["segments"]:
        segs.append({"id": s["id"], "text": json.loads(by[s["material_id"]]["content"])["text"],
                     "t0": s["target_timerange"]["start"] / US, "t1": (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / US})
spans, t = [], 0.0
for sh in spec["shots"]: spans.append((t, sh["dur"])); t += sh["dur"]
def window(o):
    if "shot" in o: a, d = spans[o["shot"]]; return a, a + d
    if "shots" in o: a0, b0 = o["shots"]; return spans[a0][0], spans[b0][0] + spans[b0][1]
    return o["at"], o["at"] + o["dur"]
GLYPH = ("←", "→", "↑", "⬆", "↗", "↖")
def role(o):
    tx = o.get("text", "")
    if tx.strip() in GLYPH: return "arrow"
    if tx.count("\n") >= 2: return "card"
    if o.get("layer", 0) == 0: return "subtitle"
    if o.get("scale", 1) >= 1.0: return "title"
    return "fixed"
CAND = {"subtitle": [0.5, 0.62, 0.38, 0.25, -0.38, -0.5], "title": [0.1, 0.25, 0.35, 0.45, -0.05, -0.2],
        "arrow": [-0.3, -0.12, -0.45, 0.0, 0.15]}
frames = rep["frames"]
fbox = {f["label"]: {b["id"]: dict(b) for b in f["boxes"] if b["kind"] != "image"} for f in frames}
def inter(a, b): return max(0, min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])) * max(0, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))
def area(a): return max(1e-6, (a["x1"] - a["x0"]) * (a["y1"] - a["y0"]))
def heat(hg, b):
    if not hg: return 0.0
    acc = n = 0.0
    for r in range(16):
        for c in range(8):
            w = inter(b, {"x0": c / 8, "x1": (c + 1) / 8, "y0": r / 16, "y1": (r + 1) / 16})
            if w: acc += hg[r][c] * w; n += w
    return acc / n if n else 0.0
def moved(b, y):
    h = b["y1"] - b["y0"]; c = (1 - y) / 2
    return dict(b, y0=c - h / 2, y1=c + h / 2)
def anchors_for(o, r, last):
    """semantic anchors: words of the text that are also on a visible sign; the destination for an arrival title"""
    tx = o.get("text", "")
    toks = {w.lower() for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]{2,}", tx)} | set(re.findall(r"[\u4e00-\u9fff]{2,}", tx))
    return {"toks": toks, "dest": r == "title" and o.get("shot") == last}
def cost(f, sid, b, y_orig, y, anc=None, dev_w=0.3):
    nb = moved(b, y); why = []
    s = 4 * heat(f.get("heat"), nb)
    if anc:                                   # stay near what the text talks about (but never on it: sign penalty below)
        tg = [sg for sg in f.get("signs", []) if len(sg["text"].strip()) >= 3 and
              (anc["dest"] or any(t in sg["text"].lower() for t in anc["toks"]))]
        if tg:
            cy = (nb["y0"] + nb["y1"]) / 2
            s += 3 * min(abs(cy - (sg["y0"] + sg["y1"]) / 2) for sg in tg)
    others = [ob for oid, ob in fbox[f["label"]].items() if oid != sid]
    third = lambda bb: min(2, int(((bb["y0"] + bb["y1"]) / 2) * 3))
    s += 0.5 * max(0, sum(1 for ob in others if third(ob) == third(nb)) - 1)     # visual balance: no pile-up in one third
    if s > 1.8: why.append("focus")
    for fc in f.get("faces", []):
        if inter(nb, fc) > 0.2 * area(fc): s += 6; why.append("face")
    for sg in f.get("signs", []):
        if len(sg["text"].strip()) >= 3 and inter(nb, sg) > 0.3 * area(sg): s += 3; why.append("sign")
    for oid, ob in fbox[f["label"]].items():
        if oid != sid and inter(nb, ob) > 0.0005: s += 20; why.append("overlap")
    if nb["y1"] > 0.80: s += 10; why.append("IG bottom")
    if nb["x1"] > 0.88 and nb["y1"] > 0.5 and nb["y0"] < 0.8: s += 8; why.append("IG right")
    if nb["y0"] < 0.06: s += 10; why.append("top bar")
    if nb["y0"] < -0.01 or nb["y1"] > 1.01: s += 100
    return s + dev_w * abs(y - y_orig), why

items = []
for k, o in enumerate(spec["texts"]):
    r = role(o)
    if r in ("card", "fixed") or o.get("layout") == "fixed" or o.get("why"): continue   # designer intent wins
    a, b = window(o)
    sg = next((s for s in segs if s["text"] == o["text"] and abs(s["t0"] - a) < 0.06), None)
    if not sg: continue
    fs = [f for f in frames if sg["t0"] <= f["t"] < sg["t1"] and sg["id"] in fbox[f["label"]]]
    if fs: items.append({"k": k, "role": r, "id": sg["id"], "frames": fs, "y0": o.get("y", 0.0),
                         "anc": anchors_for(o, r, len(spec["shots"]) - 1), "dev": 1.0 if r == "arrow" else 0.3})
out = copy.deepcopy(spec); log = []
def total(it, y): return sum(cost(f, it["id"], fbox[f["label"]][it["id"]], it["y0"], y, it.get("anc"), it.get("dev", 0.3))[0] for f in it["frames"])
def apply(it, y):
    for f in it["frames"]: fbox[f["label"]][it["id"]] = moved(fbox[f["label"]][it["id"]], y)
    out["texts"][it["k"]]["y"] = y
subs = [i for i in items if i["role"] == "subtitle"]
if subs:   # 1) subtitles first: one home (the designer's most common y), designer exceptions kept, collisions fixed
    from collections import Counter
    home0 = Counter(i["y0"] for i in subs).most_common(1)[0][0]
    core = [i for i in subs if i["y0"] == home0]
    score = lambda y: sum(total(i, y) for i in core)
    home = min(CAND["subtitle"], key=score)
    if home != home0 and score(home) < score(home0) - 0.8 * len(core):
        log.append(f"subtitle home y {home0} -> {home} (clearly calmer for {len(core)} lines)")
    else: home = home0
    for it in subs:
        base_y = home if it["y0"] == home0 else it["y0"]          # keep deliberate exceptions
        base = total(dict(it, y0=base_y), base_y)
        why = sorted({w for f in it["frames"] for w in cost(f, it["id"], fbox[f["label"]][it["id"]], base_y, base_y)[1]})
        best = min(CAND["subtitle"], key=lambda y: total(dict(it, y0=base_y), y))
        if {"face", "sign", "overlap", "IG bottom", "IG right", "top bar"} & set(why) and total(dict(it, y0=base_y), best) < base - 1.0:
            apply(it, best); log.append(f"subtitle '{spec['texts'][it['k']]['text'][:16]}': y {base_y} -> {best} (hit: {', '.join(why)})")
        elif base_y != it["y0"]: apply(it, base_y)
for r in ("title", "arrow"):   # 2) then titles and arrows, each placed around the settled subtitles
    for it in [i for i in items if i["role"] == r]:
        old = total(it, it["y0"]); best = min(CAND[r], key=lambda y: total(it, y))
        if total(it, best) < old - 0.5:
            why = sorted({w for f in it["frames"] for w in cost(f, it["id"], fbox[f["label"]][it["id"]], it["y0"], it["y0"])[1]})
            apply(it, best); log.append(f"{r} '{spec['texts'][it['k']]['text'][:16]}': y {it['y0']} -> {best} (was: {', '.join(why) or 'busier area'})")
json.dump(out, open(out_p, "w"), ensure_ascii=False, indent=1)
open(out_p[:-5] + ".layout.md", "w").write("# Auto-layout — " + os.path.basename(out_p) + "\n\n" + ("\n".join("- " + x for x in log) or "- nothing to move") + "\n")
print(f"auto-layout: {len(log)} change(s) -> {out_p}"); [print("  " + x) for x in log]
