"""Visual QA for a built CapCut draft (read-only). Complements check.py (structure) with what the viewer sees.
usage: python3 -I qa.py <draft_dir> [lang zh-TW|ja|en] [--no-loop] [--spec <spec.json>]  (--spec: honour L2 "why"/design_overrides)
Writes <scratch>/qa/<name>/: storyboard.jpg (one tile per shot + seam), f00.jpg…, report.md, report.json.
Exit 1 if any FAIL. Every result is PASS / WARN / FAIL / UNVERIFIED (= cannot be checked without CapCut's renderer).

What is checked
 1 text inside canvas; no two texts overlapping at the same time; texts out of Instagram UI zones
   (bottom 20 %, right button column) — positions use the calibrated model below
 2 arrow direction vs real camera pan in that shot (pan_track; positive cum = camera turned LEFT)
 3 pacing: shot lengths, max speed, subtitle reading speed per language
 4 loop seam: frame difference between the last and the first frame
 5 resources: 花字/stickers whose look is not yet verified (library.json status) -> UNVERIFIED
 7 negative space (with --spec): dead vs natural empty areas, information-density curve (space.py)
 6 audio: voice completeness (every spoken phrase on the timeline), edits in pauses, subtitle starts with each voice
   line (±0.3 s) and stays until it ends, voice level (bin/audio_probe), voice/footage/music volumes, music licence
Calibration (2026-11-30, a real CapCut 9.5 export vs its draft): CJK glyph width on the 1080 canvas
= font size 15 × K 6.3 × clip scale; centre = ((1+x)/2·W, (1−y)/2·H). Position error measured < 2 %.
Text effects are drawn as plain text inside a dashed pink box (shape not simulated)."""
import math, hashlib, json, os, re, runpy, subprocess, sys
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin")
REF = os.path.join(HERE, "..", "references")
K = 6.3
draft = os.path.abspath(sys.argv[1]); name = os.path.basename(draft.rstrip("/"))
SPEC = sys.argv[sys.argv.index("--spec") + 1] if "--spec" in sys.argv else None     # L2 design reasons ("why", design_overrides)
_args = [a for i, a in enumerate(sys.argv[2:], 2) if not a.startswith("--") and sys.argv[i - 1] != "--spec"]
lang = _args[0] if _args else None
expect_loop = "--no-loop" not in sys.argv
if not lang:
    lang = "ja" if "_JA_" in name else "en" if "_EN_" in name else "zh-TW"
CPS = {"zh-TW": 6.0, "ja": 8.0, "en": 15.0}[lang]        # comfortable reading speed, characters per second
OUT = os.path.join(C["qa"], name); os.makedirs(OUT, exist_ok=True)
QCACHE = C["qa_cache"]; os.makedirs(QCACHE, exist_ok=True)

j = json.load(open(os.path.join(draft, "draft_info.json")))
M = j["materials"]; by = {m["id"]: (k, m) for k, l in M.items() if isinstance(l, list) for m in l if isinstance(m, dict) and "id" in m}
LIBJ = os.path.join(C["library"], "library.json")
lib = json.load(open(LIBJ))["items"] if os.path.exists(LIBJ) else {}
libn = {}
for e in lib.values(): libn.setdefault(e["name"], e)
US = 1e6; total = j["duration"] / US
res = []
def add(level, what, detail=""): res.append((level, what, detail))

# ---- timeline model ----
shots = []
main_v = next(t for t in j["tracks"] if t["type"] == "video")     # first video track = footage; later ones = graphics
for t in [main_v]:
    for s in t["segments"]:
        m = by[s["material_id"]][1]
        shots.append({"t0": s["target_timerange"]["start"] / US, "dur": s["target_timerange"]["duration"] / US,
                      "src": m["path"], "s0": s["source_timerange"]["start"] / US, "speed": s.get("speed", 1.0),
                      "scale": s["clip"]["scale"]["x"]})
shots.sort(key=lambda x: x["t0"])
def src_at(t):
    for sh in shots:
        if sh["t0"] <= t < sh["t0"] + sh["dur"] + 1e-6:
            return sh, sh["s0"] + (t - sh["t0"]) * sh["speed"]
    sh = shots[-1]; return sh, sh["s0"] + sh["dur"] * sh["speed"] - 0.05

over = []   # overlays with time spans
for ti, t in enumerate(j["tracks"]):
    for s in t["segments"]:
        a, d = s["target_timerange"]["start"] / US, s["target_timerange"]["duration"] / US
        k, m = by[s["material_id"]]
        cl = s.get("clip") or {}
        base = {"t0": a, "t1": a + d, "x": cl.get("transform", {}).get("x", 0), "y": cl.get("transform", {}).get("y", 0),
                "scale": cl.get("scale", {}).get("x", 1), "rot": cl.get("rotation", 0), "track": ti, "id": s["id"]}
        if t["type"] == "text":
            c = json.loads(m["content"]); st = c["styles"][0]
            fx = [by[r][1].get("name") for r in s["extra_material_refs"] if r in by and by[r][0] == "effects" and by[r][1].get("type") == "text_effect"]
            eid = (st.get("effectStyle") or {}).get("id")      # CapCut renders the effect named INSIDE the style too
            if eid and not fx: fx = [next((e["name"] for e in lib.values() if e.get("resource_id") == eid), "effect " + eid)]
            col = st.get("fill", {}).get("content", {}).get("solid", {}).get("color", [1, 1, 1])
            over.append(dict(base, kind="text", text=c["text"], maxw=m.get("line_max_width", 0.82), size=st.get("size", 15), font=(st.get("font") or {}).get("path"),
                             color="#%02X%02X%02X" % tuple(int(v * 255) for v in col[:3]), fx=(fx[0] if fx else "")))
        elif t["type"] == "video" and t is not main_v:              # designed graphic layer (graphic.swift PNG)
            nm = m.get("material_name") or os.path.basename(m.get("path", ""))
            dm = re.search(r"arrow_(left|right|up)", nm)
            over.append(dict(base, kind="image", name=nm, img=m.get("path"), native=None, gdir=dm.group(1) if dm else None))
        elif t["type"] == "sticker":
            e = libn.get(m.get("name"), {})
            over.append(dict(base, kind="sticker", name=m.get("name"), img=e.get("preview"), native=e.get("arrow_native")))

# ---- frames to render: middle of each shot + seam frames ----
frames = []
def frame_at(t, label):
    sh, st = src_at(t)
    ovs = [dict(o, id=o["id"]) for o in over if o["t0"] <= t < o["t1"]]
    frames.append({"label": label, "t": round(t, 2), "src": sh["src"], "srcTime": round(st, 3),
                   "overlays": [{k: v for k, v in o.items() if k not in ("t0", "t1")} | ({"rot": o["rot"]}) for o in ovs]})
for i, sh in enumerate(shots):
    frame_at(sh["t0"] + min(sh["dur"] * 0.5, 1.2), f"#{i} {sh['t0'] + min(sh['dur'] * .5, 1.2):.1f}s")
frame_at(total - 0.04, f"END {total:.1f}s")
frame_at(0.0, "START 0s")
sh_end, src_end = src_at(total - 0.001)
job = {"canvas": [j["canvas_config"]["width"], j["canvas_config"]["height"]], "k": K, "frames": frames,
       "compare": [{"name": "loop_seam", "a": {"src": sh_end["src"], "srcTime": src_end - 0.03}, "b": {"src": shots[0]["src"], "srcTime": shots[0]["s0"]}},
                   {"name": "baseline_adjacent", "a": {"src": shots[0]["src"], "srcTime": shots[0]["s0"]},
                    "b": {"src": shots[0]["src"], "srcTime": shots[0]["s0"] + shots[0]["speed"] / 30}}]}
jp = os.path.join(OUT, "job.json"); json.dump(job, open(jp, "w"), ensure_ascii=False)
r = subprocess.run([os.path.join(BIN, "qa_render"), jp, OUT], capture_output=True, text=True)
if r.returncode: sys.exit("qa_render failed: " + r.stderr[-500:])
rep = json.load(open(os.path.join(OUT, "render.json")))

# ---- 1 layout ----
textbox = {}
for f in rep["frames"]:
    bx = [b for b in f["boxes"] if b["kind"] != "image"]      # graphics are designed in canvas coordinates
    for b in bx:
        o = next(o for o in over if o["id"] == b["id"])
        tag = (o.get("text") or o.get("name") or "").replace("\n", " ")[:24]
        if b["x0"] < -0.01 or b["x1"] > 1.01 or b["y0"] < -0.01 or b["y1"] > 1.01:
            add("FAIL", f"off-canvas at {f['label']}", tag)
        if b["y1"] > 0.80 and b["kind"] == "text":
            add("WARN", f"text in IG bottom UI zone at {f['label']}", tag)
        if b["x1"] > 0.88 and 0.5 < b["y1"] <= 0.8 and b["kind"] == "text":
            add("WARN", f"text under IG right buttons at {f['label']}", tag)
        if b["y0"] < 0.06:
            add("WARN", f"element in top status-bar zone at {f['label']}", tag)
        textbox[(f["label"], b["id"])] = (b, tag)
    for i in range(len(bx)):
        for k in range(i + 1, len(bx)):
            a, b = bx[i], bx[k]
            ix = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]); iy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
            if ix > 0.01 and iy > 0.005:
                ta, tb = textbox[(f["label"], a["id"])][1], textbox[(f["label"], b["id"])][1]
                lvl = "FAIL" if a["kind"] == "text" and b["kind"] == "text" else "WARN"   # sticker size is approximate
                add(lvl, f"overlap at {f['label']}", f"'{ta}' × '{tb}'")
# subtitles/titles covering readable signs in the footage (Vision OCR)
for f in rep["frames"]:
    for b in f["boxes"]:
        if b["kind"] != "text": continue
        for sg in f.get("signs", []):
            ix = min(b["x1"], sg["x1"]) - max(b["x0"], sg["x0"]); iy = min(b["y1"], sg["y1"]) - max(b["y0"], sg["y0"])
            area = (sg["x1"] - sg["x0"]) * (sg["y1"] - sg["y0"])
            if ix > 0 and iy > 0 and ix * iy > 0.3 * area and len(sg["text"].strip()) >= 3:
                add("WARN", f"text covers a sign at {f['label']}", f"'{textbox[(f['label'], b['id'])][1]}' over sign '{sg['text'][:20]}'")
# composition (Vision faces + attention saliency on the composed frame; see storyboard: green = face, blue dots = focus)
def inter(a, b): return max(0, min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])) * max(0, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))
def area(a): return max(1e-6, (a["x1"] - a["x0"]) * (a["y1"] - a["y0"]))
def heat_mean(hg, b):
    """mean attention (0..1) under a box; hg = 16x8 grid, row 0 = top (qa_render)"""
    if not hg: return None
    acc = n = 0.0
    for r in range(16):
        for c in range(8):
            cell = {"x0": c / 8, "x1": (c + 1) / 8, "y0": r / 16, "y1": (r + 1) / 16}
            w = inter(b, cell)
            if w > 0: acc += hg[r][c] * w; n += w
    return acc / n if n else None
GLYPH_ONLY = lambda t: t.strip() in ("←", "→", "↑", "⬆", "↗", "↖")
comp_issue = False
for f in rep["frames"]:
    tb = [b for b in f["boxes"] if b["kind"] == "text"]
    for b in tb:
        tag = textbox[(f["label"], b["id"])][1]
        for fc in f.get("faces", []):
            if inter(b, fc) > 0.2 * area(fc):
                add("WARN", f"text covers a face at {f['label']}", f"'{tag}'"); comp_issue = True; break
        o = next(o for o in over if o["id"] == b["id"])
        hm = heat_mean(f.get("heat"), b)
        if hm is not None and hm > 0.45 and not GLYPH_ONLY(o.get("text", "")):
            add("WARN", f"text over the focal area at {f['label']}", f"'{tag}' sits where the eye goes (attention {hm:.2f} > 0.45)"); comp_issue = True
    big = [b for b in tb if (lambda o: o["scale"] >= 1.0 and not GLYPH_ONLY(o.get("text", "")))(next(o for o in over if o["id"] == b["id"]))]
    if len(big) > 1: add("WARN", f"two headlines compete at {f['label']}", " / ".join(textbox[(f['label'], b['id'])][1] for b in big)); comp_issue = True
    nb = [b for b in f["boxes"] if b["kind"] != "image"]
    if len(nb) > 4: add("WARN", f"busy frame at {f['label']}", f"{len(nb)} overlays at once (≤4 reads cleanly)"); comp_issue = True
if not comp_issue: add("PASS", "composition", "no text over faces or the focal area (attention heat ≤ 0.45), one headline at a time, ≤4 overlays")
if not any(x[0] in ("FAIL", "WARN") and ("canvas" in x[1] or "overlap" in x[1] or "zone" in x[1] or "buttons" in x[1]) for x in res):
    add("PASS", "layout", "all texts/stickers inside canvas, no overlaps, clear of IG UI zones")

# ---- 2 arrow direction vs camera pan ----
def pan_csv(src):
    h = hashlib.sha1((src + str(os.path.getmtime(src))).encode()).hexdigest()[:16]
    p = os.path.join(QCACHE, h + "_pan.csv")
    if not os.path.exists(p):
        with open(p, "w") as fh: subprocess.run([os.path.join(BIN, "pan_track"), src, "0.5"], stdout=fh, check=True)
    rows = [l.split(",") for l in open(p).read().split()[1:]]
    return [(float(a), int(b)) for a, b, _ in rows]
GLYPH = {"←": "left", "→": "right", "↑": "up", "⬆": "up", "↓": "down"}
def eff_dir(o):
    if o["kind"] == "text":
        t = o["text"].strip()   # only a text that IS an arrow counts (→ inside a checklist line is a bullet)
        return GLYPH.get(t[0]) if 1 <= len(t) <= 2 and t[0] in GLYPH else None
    if o["kind"] == "image": return o.get("gdir")
    nat = o.get("native")
    if nat not in ("up", "left", "right"): return None
    ang = {"up": 0, "right": 90, "down": 180, "left": 270}[nat] + o["rot"]
    return {0: "up", 90: "right", 180: "down", 270: "left"}.get(round(ang / 90) * 90 % 360)
arrows = [o for o in over if eff_dir(o)]
for o in arrows:
    d = eff_dir(o)
    sh, s_mid = src_at((o["t0"] + o["t1"]) / 2)
    if d == "up":
        add("PASS", f"arrow ↑ at {o['t0']:.1f}s", "straight on — no pan check needed"); continue
    pan = pan_csv(sh["src"])
    a0 = sh["s0"] + (o["t0"] - sh["t0"]) * sh["speed"] - 0.5
    a1 = sh["s0"] + (o["t1"] - sh["t0"]) * sh["speed"] + 0.5
    cum = sum(s for t, s in pan if a0 <= t <= a1)
    seen = "left" if cum > 25 else "right" if cum < -25 else None
    if seen is None:
        add("UNVERIFIED", f"arrow {d} at {o['t0']:.1f}s", f"no clear camera turn in source {a0:.1f}–{a1:.1f}s (pan {cum:+d}); arrival/sign arrows are normal here — confirm by eye")
    elif seen == d:
        add("PASS", f"arrow {d} at {o['t0']:.1f}s", f"camera turns {seen} (pan {cum:+d})")
    else:   # pan is a camera-motion proxy, not ground truth. A STRONG opposite turn blocks (Facts gate) until the
            # spec is fixed or the arrow is proven by footage frames; a weak one is a mandatory route-evidence review.
        add("FAIL" if abs(cum) >= 60 else "WARN", f"arrow {d} at {o['t0']:.1f}s",
            f"camera turns {seen} in source {a0:.1f}–{a1:.1f}s (pan {cum:+d}); mandatory route evidence review; camera pan alone is not route truth")

# ---- 3 pacing ----
lens = [s["dur"] for s in shots]
mx = max(s["speed"] for s in shots)
CAP = json.load(open(SPEC)).get("max_sec", 35) if SPEC else 35
add("PASS" if total <= CAP else "FAIL", "duration", f"{total:.1f}s (cap {CAP})")
add("PASS" if mx <= 2.0 else "WARN", "max speed", f"{mx:.2f}× (≤2.0 looks natural; clean style ≤1.8)")
add("PASS" if max(lens) <= 4.5 else "WARN", "shot lengths", f"avg {sum(lens)/len(lens):.1f}s, min {min(lens):.1f}, max {max(lens):.1f}")
first_text = min((o["t0"] for o in over if o["kind"] == "text"), default=99)
add("PASS" if first_text < 0.5 else "WARN", "hook text in first 0.5 s", f"first text at {first_text:.1f}s")
for o in over:
    if o["kind"] != "text" or len(o["text"]) < 3 or any(c in GLYPH for c in o["text"]): continue
    if lang == "en": need = len(o["text"]) / CPS
    else:   # CJK chars 1 unit each, a Latin word (brand/sign name) ~ 2 units
        need = (len(re.findall(r"[^\x00-\x7F\s，。、！？…：]", o["text"])) + 2 * len(re.findall(r"[A-Za-z0-9\-]+", o["text"]))) / CPS
    if need > (o["t1"] - o["t0"]) + 0.05:
        add("WARN", f"reading time at {o['t0']:.1f}s", f"'{o['text'][:20]}' needs {need:.1f}s, shown {o['t1']-o['t0']:.1f}s")

# ---- 4 loop seam ----
cmp = {c["name"]: c["meanAbsDiff"] for c in rep["compare"]}
seam, base = cmp.get("loop_seam"), cmp.get("baseline_adjacent", 1)
if seam is not None:
    ok = seam <= max(3 * base, 12)
    add(("PASS" if ok else "WARN") if expect_loop else "INFO", "loop seam (last→first frame)",
        f"diff {seam:.1f} vs adjacent-frame baseline {base:.1f} → {'seamless' if ok else 'visible jump'}")

# ---- 5 resources not yet verified by eye ----
for o in over:
    nm = o.get("fx") or o.get("name")
    if not nm: continue
    st = libn.get(nm, {}).get("status", "unverified")
    if st != "verified": add("UNVERIFIED", f"look of '{nm}'", f"status {st}; check in CapCut")
if any(o["kind"] == "text" and any(c in GLYPH for c in o["text"]) for o in over):
    add("UNVERIFIED", "glyph arrows rendered with 花字", "not yet seen in CapCut")

# ---- 6 audio: voice completeness, A/V + subtitle sync, mix balance (measured on the real voice file) ----
aud = []
for t in j["tracks"]:
    if t["type"] != "audio": continue
    for sg in t["segments"]:
        m = by[sg["material_id"]][1]
        aud.append({"track": t.get("name") or "", "path": m.get("path"), "vol": sg.get("volume", 1.0),
                    "a": sg["target_timerange"]["start"] / US, "d": sg["target_timerange"]["duration"] / US,
                    "s": sg["source_timerange"]["start"] / US})
voice = [x for x in aud if x["track"] == "voice"]; sfx = [x for x in aud if x["track"] == "sfx"]
music = [x for x in aud if x["track"] not in ("voice", "sfx")]
vvol = [(s["target_timerange"]["start"] / US, (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / US, s.get("volume", 0))
        for t in j["tracks"] if t["type"] == "video" for s in t["segments"]]
if aud:
    vstat = (json.load(open(C["verified_file"])) if os.path.exists(C["verified_file"]) else {}).get("audio_template", {}).get("status", "unverified")
    if vstat != "verified": add("UNVERIFIED", "audio track accepted by CapCut", f"audio template status {vstat}: open the draft in CapCut once and play it")
    add("UNVERIFIED", "final mix by ear", "levels are checked by numbers; listen once in CapCut before export")
if voice:
    vp = voice[0]["path"]
    pr = json.loads(subprocess.run([os.path.join(BIN, "audio_probe"), vp], capture_output=True, text=True).stdout or "{}")
    spoken = pr.get("segments", [])
    used = [(x["s"], x["s"] + x["d"]) for x in voice]
    def cover(a, b): return sum(max(0, min(b, v1) - max(a, v0)) for v0, v1 in used)
    lost = [(a, b) for a, b in spoken if cover(a, b) < 0.8 * (b - a)]
    add("FAIL" if lost else "PASS", "voice completeness",
        (f"spoken audio not on the timeline: " + ", ".join(f"{a:.2f}-{b:.2f}s" for a, b in lost[:4])) if lost else f"all {len(spoken)} spoken phrases used in {len(voice)} segments")
    silent = [x for x in voice if sum(max(0, min(x['s'] + x['d'], b) - max(x['s'], a)) for a, b in spoken) < 0.3 * x["d"]]
    if silent: add("FAIL", "voice segments without speech", ", ".join(f"at {x['a']:.2f}s" for x in silent[:4]))
    cut = [x for x in voice for a, b in spoken if a + 0.05 < x["s"] < b - 0.05 or a + 0.05 < x["s"] + x["d"] < b - 0.05]
    add("WARN" if cut else "PASS", "voice cut points", (f"{len(cut)} segment edge(s) fall inside a word" if cut else "every edit falls in a pause"))
    late = [x for x in voice if x["a"] + x["d"] > total + 1e-3]
    if late: add("FAIL", "voice past the end", f"{len(late)} segment(s) end after {total:.1f}s")
    # the subtitle track = the text track whose items best line up with the voice starts (titles live on other tracks)
    ttracks = {o["track"] for o in over if o["kind"] == "text"}
    hit = lambda tr: sum(any(abs(o["t0"] - x["a"]) <= 0.3 for o in over if o["track"] == tr) for x in voice)
    subtr = max(ttracks, key=hit) if ttracks else None
    subs = [o for o in over if o["kind"] == "text" and o["track"] == subtr]
    nosub = [x for x in voice if not any(abs(o["t0"] - x["a"]) <= 0.3 for o in subs)]
    def shown_until(x):        # follow the chain of subtitles from the clip start (one clip may carry several subtitles)
        t = x["a"]
        for o in sorted(subs, key=lambda o: o["t0"]):
            if o["t0"] <= t + 0.3 and o["t1"] > t: t = o["t1"]
        return t
    early = [x for x in voice if any(abs(o["t0"] - x["a"]) <= 0.3 for o in subs) and shown_until(x) < x["a"] + x["d"] - 0.1]
    add("WARN" if nosub else "PASS", "subtitle starts with each voice line",
        (f"no subtitle within ±0.3 s of voice at " + ", ".join(f"{x['a']:.2f}s" for x in nosub[:5])) if nosub else f"{len(voice)}/{len(voice)} lines")
    if early: add("WARN", "subtitle leaves before the voice ends", ", ".join(f"{x['a']:.2f}s" for x in early[:5]))
    pk, lv = pr.get("peak_db", 0), pr.get("voiced_rms_db", -99)
    vv = min(x["vol"] for x in voice)                 # judged on the MIX (file level + track gain), no fixed volume floor
    gdb = 20 * math.log10(max(vv, 1e-4)); mpk, mlv = round(pk + gdb, 2), round(lv + gdb, 2)
    add("PASS" if mpk <= -1.0 and -24 <= mlv <= -10 else "FAIL" if mpk > 0.5 or mlv < -30 else "WARN", "voice level (mixed)",
        f"peak {mpk} dBFS (≤ -1), voiced RMS {mlv} dBFS (-24…-10) · file {pk}/{lv} dBFS × volume {vv:.2f}")
    amb = max([vl for a0, a1, vl in vvol if any(x["a"] < a1 and x["a"] + x["d"] > a0 for x in voice)] or [0])
    add("PASS" if amb <= 0.15 else "FAIL" if amb > 0.5 else "WARN", "footage sound under voice", f"max clip volume under the voice {amb:.2f} (≤ 0.15)")
    solo = max([vl for a0, a1, vl in vvol] or [0])
    if solo > amb: add("PASS" if solo <= 0.5 else "WARN", "footage sound without voice", f"max {solo:.2f} (≤ 0.5): ambience between lines, check by ear")
    if music:
        mv = max(x["vol"] for x in music)
        add("PASS" if mv <= 0.25 else "WARN" if mv <= 0.35 else "FAIL", "music under voice", f"music volume {mv:.2f} (≤ 0.25)")
if sfx:
    sv = max(x["vol"] for x in sfx)
    add("PASS" if sv <= 0.4 else "WARN" if sv <= 0.6 else "FAIL", "sound effects under voice", f"{len(sfx)} hits, volume ≤ {sv:.2f} (≤ 0.4); taste by ear")
    for pth in sorted({x["path"] for x in sfx}):
        man = os.path.splitext(pth or "")[0] + ".json"
        lic = json.load(open(man)).get("licence") if os.path.exists(man) else None
        add("PASS" if lic and lic != "UNVERIFIED" else "UNVERIFIED", "sfx licence", f"{os.path.basename(pth)}: {lic or 'no manifest - confirm the licence'}")
for x in music:
    lic = os.path.realpath(x["path"] or "").startswith(os.path.realpath(C["brand_dir"]))
    add("PASS" if lic else "UNVERIFIED", "music licence", (os.path.basename(x["path"]) + (" (in Brand/, licensed)" if lic else " - not in Brand/: confirm the licence")))

# de-duplicate, order
seen_k, out = set(), []
for x in res:
    if (x[0], x[1]) in seen_k: continue
    seen_k.add((x[0], x[1])); out.append(x)
# ---- 7 negative space (space.py): dead space in transit shots = L2 WARN; density curve for rhythm ----
if SPEC:
    sr = subprocess.run([sys.executable, "-I", os.path.join(HERE, "space.py"), draft, SPEC], capture_output=True, text=True)
    try:
        sp_res = json.load(open(os.path.join(OUT, "space.json")))
        dead = [o for o in sp_res if o["verdict"] == "dead"]
        for o in dead: out.append(("WARN", f"dead space at {o['label']}", o["why"] + " → space_fill.py (or a reason in the spec)"))
        if not dead: out.append(("PASS", "negative space", "empty areas are natural (subject/brand/sky) or small"))
        out.append(("INFO", "information density curve", " ".join(str(o["density"]) for o in sp_res)))
    except (OSError, ValueError) as e:
        out.append(("UNVERIFIED", "negative space", f"space.py failed: {e}"))
# ---- rule tiers: L2 design defaults may be broken with a written reason (references/effects-palette.md) ----
# FAILs are L1 and are never downgraded. A WARN becomes INFO "intentional" when the spec explains it:
#   per text  {"text": "到了！", ..., "why": "arrival label names the destination"}
#   per video {"design_overrides": {"busy frame": "recap card is an intentional info burst"}}  (key = words of the check)
if SPEC:
    sp = json.load(open(SPEC))
    nz = lambda x: "".join(x.split())                    # compare without spaces/newlines (multi-line cards)
    whys = [(nz(t["text"])[:12], t["why"]) for t in sp.get("texts", []) if t.get("why")]
    ov = sp.get("design_overrides", {})
    for n, (lv, what, det) in enumerate(out):
        if lv != "WARN": continue
        r = next((w for k, w in ov.items() if k.lower() in what.lower()), None) or next((w for tag, w in whys if tag and tag in nz(det)), None)
        if r: out[n] = ("INFO", what + " (L2, intentional)", det + " — why: " + r)
order = {"FAIL": 0, "WARN": 1, "UNVERIFIED": 2, "INFO": 3, "PASS": 4}
out.sort(key=lambda x: order[x[0]])
cnt = {k: sum(1 for x in out if x[0] == k) for k in order}
md = [f"# Visual QA — {name}", "", f"{total:.1f}s · lang {lang} · storyboard: storyboard.jpg (approximate render: real footage + real fonts; 花字 not simulated)", "",
      "| result | check | detail |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in out]
open(os.path.join(OUT, "report.md"), "w").write("\n".join(md) + "\n")
json.dump({"name": name, "counts": cnt, "results": out}, open(os.path.join(OUT, "report.json"), "w"), ensure_ascii=False, indent=1)
print(f"QA {name}: " + ", ".join(f"{k} {v}" for k, v in cnt.items() if v) + f"\n  -> {OUT}/report.md, storyboard.jpg")
for a, b, c in out:
    if a in ("FAIL", "WARN"): print(f"  {a}: {b} — {c}")
sys.exit(1 if cnt["FAIL"] else 0)
