"""AI Video Studio spec-driven CapCut draft builder (verified on CapCut 9.5.0 macOS).

Writes ONLY into <scratch>/drafts (studio_config.py). Installing into CapCut is a separate step (install_draft.sh).
The base draft supplies style templates (2nd video clip, 2nd text, 1st arrow sticker); every
referenced material is duplicated with new ids. Effects/stickers/animations/audio templates are
harvested read-only from the user's real CapCut drafts ("library_dir"), so only resources that are
already downloaded on this Mac are used.

spec keys (see ../references/spec.md):
  sources[{path,durationUs,width,height}] (from probe_media), shots[{src,dur,speed,file,transition}],
  texts[...], arrows[...], stickers[...], arrow{name,native,anim,scale}, music{path,durationUs,start,volume}, sfx{path,durationUs,volume,hits[{at,src,dur,name}]},
  voice{path,durationUs,volume,segments[{at,src,dur,text}]} (written by voice_fit.py),
  font, highlight, stroke, keywords, max_sec (default 35), library_dir
usage: python3 -I build.py <base_dir> <out_dir> <spec.json>
"""
import copy, json, os, shutil, sys, uuid, runpy
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

base, out, spec_p = sys.argv[1:4]
root = os.path.realpath(C["drafts"])
for p in (base, out):
    rp = os.path.realpath(p)
    if rp == root or os.path.commonpath([root, rp]) != root:
        sys.exit(f"refusing: {p} is not inside {C['drafts']}")
if os.path.lexists(out):
    sys.exit(f"refusing: {out} already exists")
spec = json.load(open(spec_p))
validate = runpy.run_path(os.path.join(os.path.dirname(__file__), "validate_spec.py"))["validate"]
errors = validate(spec, files=True)
if errors: sys.exit("spec preflight FAIL:\n" + "\n".join(errors))
uid = lambda: str(uuid.uuid4()).upper()
rgb = lambda h: [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
u16 = lambda s: len(s.encode("utf-16-le")) // 2
US = 1_000_000
MAX = spec.get("max_sec", 35)

# ---- validate the spec before touching anything ----
sources = spec["sources"]
for s in sources:
    if not os.path.isfile(s["path"]): sys.exit(f"source missing: {s['path']}")
plan_total = sum(round(s["dur"] * US) for s in spec["shots"])
if plan_total > MAX * US: sys.exit(f"too long: {plan_total / US:.1f}s > {MAX}s")
for i, s in enumerate(spec["shots"]):
    src = sources[s.get("file", 0)]
    end = round(s["src"] * US) + round(round(s["dur"] * US) * s.get("speed", 1))
    if s["src"] < 0 or end > src["durationUs"]: sys.exit(f"shot {i}: source range {s['src']}s..{end / US:.2f}s outside {src['durationUs'] / US:.2f}s")
if spec.get("music") and not os.path.isfile(spec["music"]["path"]): sys.exit(f"music missing: {spec['music']['path']}")

FINAL, out = out, out.rstrip("/") + ".building"   # build in a temp folder; renamed only on success
if os.path.lexists(out): sys.exit(f"refusing: temporary build path exists: {out}")
import atexit
atexit.register(lambda: os.path.isdir(out) and shutil.rmtree(out))   # any failure leaves nothing behind
shutil.copytree(base, out, ignore=shutil.ignore_patterns("*.mcpbak-*", "*.postfixbak-*", "*.tmp", ".locked", "*.bak"))
meta_p = os.path.join(out, "draft_meta_info.json")
meta = json.load(open(meta_p))
meta.update(draft_id=uid(), draft_name=os.path.basename(FINAL.rstrip("/")),
            draft_fold_path=os.path.realpath(FINAL), draft_root_path=os.path.dirname(os.path.realpath(FINAL)))
info = os.path.join(out, "draft_info.json")
j = json.load(open(info))
mirror = os.path.join(out, "Timelines", j["id"], "draft_info.json")
M = j["materials"]
by_id = {m["id"]: (k, m) for k, lst in M.items() if isinstance(lst, list) for m in lst if isinstance(m, dict) and "id" in m}
trk = lambda typ: next(t for t in j["tracks"] if t["type"] == typ)
vt, tt, st = trk("video"), trk("text"), trk("sticker")
T_V, T_T, T_S = copy.deepcopy(vt["segments"][1]), copy.deepcopy(tt["segments"][1]), copy.deepcopy(st["segments"][0])
CW, CH = j["canvas_config"]["width"], j["canvas_config"]["height"]

# ---- read-only library of resources already downloaded on this Mac ----
LIB, AUDIO_TPL = {}, None
LIBD = spec.get("library_dir", C["capcut_projects"])
for d in sorted(os.listdir(LIBD)) if os.path.isdir(LIBD) else []:
    lp = os.path.join(LIBD, d, "draft_info.json")
    if d.startswith(C["draft_prefix"]) or not os.path.exists(lp): continue
    try: lj = json.load(open(lp))
    except Exception: continue
    for k in ("effects", "stickers", "transitions"):
        for m in lj["materials"].get(k, []):
            if m.get("name") and os.path.exists(m.get("path", "")): LIB.setdefault(m["name"], (k, m, None))
    for m in lj["materials"].get("material_animations", []):
        for a in m.get("animations", []):
            if os.path.exists(a.get("path", "")): LIB.setdefault("anim:" + m["type"] + ":" + a["type"], ("material_animations", m, None))
    if AUDIO_TPL is None:
        lids = {m["id"]: (k, m) for k, l in lj["materials"].items() if isinstance(l, list) for m in l if isinstance(m, dict) and "id" in m}
        for t in lj["tracks"]:
            if t["type"] == "audio" and t["segments"]:
                s0 = t["segments"][0]
                AUDIO_TPL = ({k: v for k, v in t.items() if k != "segments"}, s0, lids[s0["material_id"]][1],
                             [lids[r] for r in s0["extra_material_refs"] if r in lids])
                break

def lib(name):
    if name not in LIB: sys.exit(f"resource not on this Mac yet: {name}. Use it once in any CapCut draft, then rebuild.")
    k, m, _ = LIB[name]; c = copy.deepcopy(m); c["id"] = uid(); M.setdefault(k, []).append(c); by_id[c["id"]] = (k, c); return c
FONT = spec.get("font")

def clone(src):
    seg = copy.deepcopy(src); seg["id"] = uid()
    k, m = by_id[src["material_id"]]; nm = copy.deepcopy(m); nm["id"] = uid(); M[k].append(nm); seg["material_id"] = nm["id"]
    by_id[nm["id"]] = (k, nm)
    refs = []
    for r in src["extra_material_refs"]:
        rk, rm = by_id[r]; c = copy.deepcopy(rm); c["id"] = uid(); M[rk].append(c); refs.append(c["id"]); by_id[c["id"]] = (rk, c)
    seg["extra_material_refs"] = refs
    return seg, nm

def new_track(like):
    t = {k: v for k, v in like.items() if k != "segments"}; t.update(id=uid(), segments=[]); return t

# ---- shots -> video track (material facts come from probe_media, never guessed) ----
vtrack = new_track(vt); t0, spans = 0, []
for i, s in enumerate(spec["shots"]):
    seg, vm = clone(T_V)
    src = sources[s.get("file", 0)]
    vm.update(path=src["path"], material_name=os.path.basename(src["path"]), duration=src["durationUs"],
              width=src["width"], height=src["height"])
    dur, sp = round(s["dur"] * US), s.get("speed", 1)
    seg["target_timerange"] = {"start": t0, "duration": dur}
    seg["source_timerange"] = {"start": round(s["src"] * US), "duration": round(dur * sp)}
    seg["speed"] = sp
    for r in seg["extra_material_refs"]:
        if by_id[r][0] == "speeds": by_id[r][1]["speed"] = sp
    fit, fill = min(CW / src["width"], CH / src["height"]), max(CW / src["width"], CH / src["height"])
    sc = round(fill / fit + 0.004, 3)  # cover the 9:16 canvas, no black bars
    seg["clip"]["scale"] = {"x": sc, "y": sc}
    seg["volume"] = s.get("volume", 0.0)
    if s.get("transition"):  # transition into the next shot (harvested from library)
        tr = lib(s["transition"]); tr["duration"] = round(s.get("transition_sec", 0.4) * US)
        seg["extra_material_refs"].append(tr["id"])
    vtrack["segments"].append(seg); spans.append((t0, dur)); t0 += dur
total = t0

def timing(o):
    if "shot" in o: return spans[o["shot"]]
    if "shots" in o:
        a, b = o["shots"]; return spans[a][0], spans[b][0] + spans[b][1] - spans[a][0]
    return round(o["at"] * US), round(o["dur"] * US)

hl_default = spec.get("highlight", C["brand"].get("colors", {}).get("brand", "#FFC700"))
def style_text(m, text, base_col, hl_words, hl_col, align, stroke, fx=None, native=False, bg=None, shadow=None):
    c = json.loads(m["content"]); b0 = c["styles"][0]
    if FONT: b0["font"] = {"path": FONT, "id": ""}; m["font_path"] = FONT
    if fx: b0["effectStyle"] = {"path": fx["path"], "id": fx["effect_id"]}
    else: b0.pop("effectStyle", None)   # BASE text carries 078: without this EVERY text rendered as 078 (found 2026-12-01 on a real export)
    if native: hl_words, base_col = [], "#FFFFFF"
    marks, pos, cuts = sorted({(text.find(k), text.find(k) + len(k)) for k in hl_words if k in text}), 0, []
    for a, b in marks:
        if a < pos: continue
        if a > pos: cuts.append((pos, a, base_col))
        cuts.append((a, b, hl_col)); pos = b
    if pos < len(text): cuts.append((pos, len(text), base_col))
    styles = []
    for a, b, col in cuts:
        x = copy.deepcopy(b0); x["range"] = [u16(text[:a]), u16(text[:b])]
        x["fill"] = {"content": {"solid": {"color": rgb(col)}, "render_type": "solid"}}
        if stroke: x["strokes"] = [{"content": {"solid": {"alpha": 1, "color": rgb(stroke["color"])}}, "width": stroke["width"]}]
        else: x.pop("strokes", None)
        styles.append(x)
    c["styles"], c["text"] = styles, text
    m["content"] = json.dumps(c, ensure_ascii=False)
    m["alignment"] = {"left": 0, "center": 1, "right": 2}[align]
    m["use_effect_default_color"] = bool(native)
    if stroke: m["border_color"], m["border_width"] = stroke["color"], stroke["width"]
    else: m["border_width"] = 0.0
    if shadow:   # soft drop shadow instead of a heavy outline (editorial look) - UNVERIFIED look until seen in CapCut
        m.update(has_shadow=True, shadow_color=shadow.get("color", "#000000"), shadow_alpha=shadow.get("alpha", 0.55),
                 shadow_smoothing=shadow.get("blur", 0.6), shadow_distance=shadow.get("dist", 4.0))
    if bg:   # CapCut text background plate (chips/labels) - UNVERIFIED look until seen in CapCut
        m.update(background_color=bg.get("color", "#000000"), background_alpha=bg.get("alpha", 0.85), background_style=1,
                 background_round_radius=bg.get("radius", 0.3), background_width=bg.get("w", 0.14), background_height=bg.get("h", 0.14))

# ---- texts: one editable track per layer ----
layers = {}
for o in spec["texts"]:
    a, d = timing(o)
    L0 = o.get("layer", 0); L = (L0, 0)
    while L in layers and any(a < x["target_timerange"]["start"] + x["target_timerange"]["duration"] and
                              x["target_timerange"]["start"] < a + d for x in layers[L]["segments"]):
        L = (L0, L[1] + 1)                       # same layer, overlapping in time -> next sub-track (CapCut forbids overlap)
    if L not in layers: layers[L] = new_track(tt)
    seg, tm = clone(T_T)
    seg["target_timerange"] = {"start": a, "duration": d}
    if isinstance(seg.get("source_timerange"), dict): seg["source_timerange"] = {"start": 0, "duration": d}
    fx = None
    if o.get("fx"):
        fx = lib(o["fx"])
        seg["extra_material_refs"] = [fx["id"] if by_id[r][0] == "effects" and by_id[r][1].get("type") == "text_effect" else r
                                      for r in seg["extra_material_refs"]]
    else:   # drop the template's text effect too
        seg["extra_material_refs"] = [r for r in seg["extra_material_refs"]
                                      if not (by_id[r][0] == "effects" and by_id[r][1].get("type") == "text_effect")]
    style_text(tm, o["text"], o.get("color", "#FFFFFF"), o.get("hl", spec.get("keywords", [])),
               o.get("hl_color", hl_default), o.get("align", "center"), o.get("stroke", spec.get("stroke")),
               fx, o.get("fx_native", False), o.get("bg"), o.get("shadow"))
    sc = o.get("scale", 0.76)
    seg["clip"]["scale"] = {"x": sc, "y": sc}
    seg["clip"]["transform"] = {"x": o.get("x", 0.0), "y": o.get("y", 0.6)}
    layers[L]["segments"].append(seg)

# ---- graphics: designed PNG layers (graphic.swift) on overlay video tracks, below all texts ----
# spec "graphics": [{"png": "/abs/card.png", "shot": 10 | "shots": [a, b] | "at": s, "dur": s, "glayer": 0, "dir": "left"}]
# Full-canvas 1080x1920 transparent PNGs, so position = canvas; "dir" marks a pictogram arrow for qa's arrow check.
import struct
glayers = {}
for g in spec.get("graphics", []):
    if not os.path.isfile(g["png"]): sys.exit(f"graphic missing: {g['png']}")
    with open(g["png"], "rb") as fh: hd = fh.read(24)
    gw, gh = struct.unpack(">II", hd[16:24])
    L = g.get("glayer", 0)
    if L not in glayers: glayers[L] = new_track(vt)
    seg, gm = clone(T_V)
    nm = os.path.basename(g["png"])
    gm.update(path=g["png"], material_name=nm, type="photo", duration=10800 * US, width=gw, height=gh)
    a, d = timing(g)
    seg["target_timerange"] = {"start": a, "duration": d}
    seg["source_timerange"] = {"start": 0, "duration": d}
    seg["speed"] = 1.0; seg["volume"] = 0.0
    for r in seg["extra_material_refs"]:
        if by_id[r][0] == "speeds": by_id[r][1]["speed"] = 1.0
    fit, fill = min(CW / gw, CH / gh), max(CW / gw, CH / gh)
    seg["clip"]["scale"] = {"x": round(fill / fit, 4), "y": round(fill / fit, 4)}
    seg["clip"]["transform"] = {"x": 0.0, "y": 0.0}
    glayers[L]["segments"].append(seg)

# ---- arrows (own track) and decorative stickers (own track) ----
strack, xtrack = new_track(st), new_track(st)
AR = spec.get("arrow", {"native": "up"})
ROT = {"up": {"up": 0.0, "right": 90.0, "left": -90.0}, "left": {"left": 0.0, "up": 90.0, "right": 180.0},
       "right": {"right": 0.0, "up": -90.0, "left": 180.0}}
def sticker_seg(name, anim):
    seg, _ = clone(T_S)
    if name: seg["material_id"] = lib(name)["id"]
    if anim: seg["extra_material_refs"] = seg["extra_material_refs"] + [lib(anim)["id"]]
    return seg
for o in spec.get("stickers", []):
    seg = sticker_seg(o["name"], o.get("anim"))
    a, d = timing(o)
    seg["target_timerange"] = {"start": a, "duration": d}; seg["source_timerange"] = {"start": 0, "duration": d}
    seg["clip"]["rotation"] = o.get("rotation", 0.0)
    seg["clip"]["transform"] = {"x": o.get("x", 0.0), "y": o.get("y", 0.0)}
    seg["clip"]["scale"] = {"x": o.get("scale", 1.0), "y": o.get("scale", 1.0)}
    xtrack["segments"].append(seg)
for o in spec.get("arrows", []):
    seg = sticker_seg(AR.get("name"), AR.get("anim"))
    if "scale" in AR: seg["clip"]["scale"] = {"x": AR["scale"], "y": AR["scale"]}
    a, d = timing(o)
    seg["target_timerange"] = {"start": a, "duration": d}
    seg["source_timerange"] = {"start": 0, "duration": d}
    seg["clip"]["rotation"] = ROT[AR.get("native", "up")][o["dir"]]
    seg["clip"]["transform"] = {"x": o.get("x", 0.0), "y": o.get("y", -0.25)}
    if "scale" in o: seg["clip"]["scale"] = {"x": o["scale"], "y": o["scale"]}
    strack["segments"].append(seg)

# ---- audio: voice-over + music, each on its own track ----
# Template: a real audio segment harvested from the user's CapCut drafts (verified by CapCut itself) wins;
# otherwise ../references/audio_template_constructed.json (UNVERIFIED until a draft built with it plays in CapCut).
AUDIO_SRC = "none"
def audio_template():
    global AUDIO_SRC
    if AUDIO_TPL is not None:
        AUDIO_SRC = "harvested"; return AUDIO_TPL
    cp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "references", "audio_template_constructed.json")
    if not os.path.exists(cp): sys.exit("no audio template: add any audio to any CapCut draft once, save, then rebuild")
    c = json.load(open(cp)); AUDIO_SRC = "constructed-UNVERIFIED"
    seg = copy.deepcopy(T_V); seg.update(c["segment_overrides"])
    refs = [by_id[r] for r in T_V["extra_material_refs"] if by_id[r][0] in c["segment_refs"]]
    return (c["track"], seg, c["material"], refs)

def audio_track(path, dur_us, segs, volume, name):
    """segs: [(at_s, src_s, dur_s)] -> one material, many editable segments on a new audio track."""
    tk, s0, am, refs = audio_template()
    tr = copy.deepcopy(tk); tr.update(id=uid(), segments=[], name=name, is_default_name=False)
    mat = copy.deepcopy(am); mat.update(id=uid(), path=path, name=os.path.basename(path), duration=dur_us)
    for k in ("music_id", "local_material_id", "request_id", "third_resource_id", "source_from"):
        if k in mat and isinstance(mat[k], str): mat[k] = ""
    M.setdefault("audios", []).append(mat)
    for at, src, d in segs:
        seg = copy.deepcopy(s0); seg.update(id=uid(), material_id=mat["id"], speed=1.0, volume=volume)
        seg["extra_material_refs"] = []
        for rk, rm in refs:
            c = copy.deepcopy(rm); c["id"] = uid()
            if rk == "speeds": c["speed"] = 1
            M.setdefault(rk, []).append(c); seg["extra_material_refs"].append(c["id"])
        seg["target_timerange"] = {"start": round(at * US), "duration": round(d * US)}
        seg["source_timerange"] = {"start": round(src * US), "duration": round(d * US)}
        tr["segments"].append(seg)
    return tr

atracks = []
if spec.get("voice"):
    vo = spec["voice"]
    if not os.path.isfile(vo["path"]): sys.exit(f"voice missing: {vo['path']}")
    vsegs = [(g["at"], g["src"], g["dur"]) for g in vo["segments"]]
    for at, src, d in vsegs:
        if at < 0 or d <= 0 or round((at + d) * US) > total or round((src + d) * US) > vo["durationUs"] + 1000:
            sys.exit(f"voice segment out of range: at {at} src {src} dur {d}")
    atracks.append(audio_track(vo["path"], vo["durationUs"], vsegs, vo.get("volume", 1.0), "voice"))
if spec.get("music"):
    mu = spec["music"]
    use = min(total, mu["durationUs"] - round(mu.get("start", 0) * US)) / US
    atracks.append(audio_track(mu["path"], mu["durationUs"], [(0, mu.get("start", 0), use)], mu.get("volume", 0.6), "music"))
if spec.get("sfx"):     # sound effects: one sheet file, every hit an editable segment on its own track
    fx = spec["sfx"]
    if not os.path.isfile(fx["path"]): sys.exit(f"sfx missing: {fx['path']}")
    hs = [(h["at"], h["src"], h["dur"]) for h in fx["hits"] if h["at"] >= 0 and round((h["at"] + h["dur"]) * US) <= total]
    if hs: atracks.append(audio_track(fx["path"], fx["durationUs"], hs, fx.get("volume", 0.35), "sfx"))
atrack = atracks[0] if atracks else None

# ---- assemble: every element on its own editable track ----
j["tracks"] = [vtrack] + [glayers[k] for k in sorted(glayers)] + [strack] + ([xtrack] if xtrack["segments"] else []) + [layers[k] for k in sorted(layers)] + atracks
ri = 14000
for ti, t in enumerate(j["tracks"]):
    for s in t["segments"]:
        s["render_index"] = ri; s["track_render_index"] = ti; ri += 1
used = {s["material_id"] for t in j["tracks"] for s in t["segments"]} | {r for t in j["tracks"] for s in t["segments"] for r in s["extra_material_refs"]}
for k in ("videos", "texts", "stickers", "speeds", "canvases", "material_animations", "effects", "transitions", "audios",
          "placeholder_infos", "sound_channel_mappings", "material_colors", "vocal_separations", "beats", "audio_fades"):
    if isinstance(M.get(k), list): M[k] = [m for m in M[k] if m.get("id") in used]
j["duration"] = total

def write(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w") as fh: json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, p)
write(info, j)
if os.path.exists(mirror): write(mirror, j)
write(meta_p, meta)
os.rename(out, FINAL)
print(f"built {os.path.basename(FINAL)}: {total / US:.1f}s, {len(spec['shots'])} shots, {len(spec['texts'])} texts, "
      f"{len(spec.get('arrows', []))} arrows, {len(spec.get('stickers', []))} stickers, {len(spec.get('graphics', []))} graphics, voice={'yes' if spec.get('voice') else 'no'}, music={'yes' if spec.get('music') else 'no'}, audio template={AUDIO_SRC}")
