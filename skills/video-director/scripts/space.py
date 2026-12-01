"""Negative Space Intelligence: where is the picture empty, and is that emptiness good design or dead space?
usage: python3 -I space.py <built_draft_dir> <spec.json>      (run qa.py first: needs <scratch>/qa/<draft>/render.json)
Writes <scratch>/qa/<draft>/space.json + space.md and prints a summary.

Per rendered keyframe (one per shot) on a 16x8 grid inside the safe area (no status bar, no IG bottom/right zones):
  empty cell = low detail (edge density < 0.12) + low attention (< 0.30) + no overlay/face/sign on it
  -> largest empty rectangle (share of the safe area), empty share, information density (overlays + arrows + labels).
Classification (the director can overrule in plan.md):
  natural  - role hook / arrival / card / brand (space isolates the subject or the brand), or a small empty block,
             or emptiness that is sky/uniform background around the focal subject (calm, intentional);
  dead     - a walking/straight/approach shot with a large empty block (>= 18 % of the safe area, or >= 28 % empty) AND low density,
             especially when it is a dip in the density curve compared with its neighbours (rhythm, continuity).
Shot roles: spec shots[i]["role"] (hook | walk | straight | approach | turn | arrival | card | brand); missing -> inferred."""
import runpy, json, os, sys
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

draft, spec_p = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
name = os.path.basename(draft.rstrip("/")); Q = os.path.join(C["qa"], name)
rep = json.load(open(os.path.join(Q, "render.json"))); spec = json.load(open(spec_p))
ROWS = range(1, 13); COLS = range(8)                 # 120..1560 px: what the viewer perceives above the IG UI
def safe(r, c): return not (c == 7 and r >= 8)        # IG right buttons (lower half)
SAFE_N = sum(1 for r in ROWS for c in COLS if safe(r, c))
def cell(r, c): return {"x0": c / 8, "x1": (c + 1) / 8, "y0": r / 16, "y1": (r + 1) / 16}
def hit(a, b): return min(a["x1"], b["x1"]) > max(a["x0"], b["x0"]) and min(a["y1"], b["y1"]) > max(a["y0"], b["y0"])

shots, t = [], 0.0
for i, s in enumerate(spec["shots"]):
    shots.append((t, t + s["dur"], s.get("role"))); t += s["dur"]
def role_of(i, f):
    r = shots[i][2]
    if r: return r
    names = " ".join(os.path.basename(g["png"]) for g in spec.get("graphics", []) if g.get("shot") == i)
    if i == 0: return "hook"
    if "route_card" in names: return "card"
    if "brand_end" in names: return "brand"
    if i == len(shots) - 1: return "brand"
    return "walk"

def max_rect(M):
    best, bi = 0, None; h = [0] * 8
    for r in range(len(M)):
        for c in range(8): h[c] = h[c] + 1 if M[r][c] else 0
        st = []
        for c in range(9):
            cur = h[c] if c < 8 else 0
            while st and h[st[-1]] >= cur:
                hh = h[st.pop()]; left = st[-1] + 1 if st else 0; w = c - left
                if hh * w > best: best, bi = hh * w, (r - hh + 1, left, r, c - 1)
            st.append(c)
    return best, bi

out = []
for f in rep["frames"]:
    if not f["label"].startswith("#"): continue
    i = int(f["label"][1:].split()[0])
    boxes = [b for b in f["boxes"] if b["kind"] != "image"]
    det, heat = f.get("detail") or [[0] * 8] * 16, f.get("heat") or [[0] * 8] * 16
    blockers = boxes + f.get("faces", []) + [s for s in f.get("signs", []) if len(s["text"].strip()) >= 3]
    M = []
    for r in ROWS:
        M.append([safe(r, c) and det[r][c] < 0.12 and heat[r][c] < 0.30 and not any(hit(cell(r, c), b) for b in blockers) for c in COLS])
    empty = sum(v for row in M for v in row) / SAFE_N
    area, rect = max_rect(M)
    frac = area / SAFE_N
    arrows = sum(1 for b in f["boxes"] if b["kind"] == "image" and "arrow_" in os.path.basename(str(b.get("id", ""))))
    dens = len(boxes)
    role = role_of(i, f)
    blk = None
    if rect:
        r0, c0, r1, c1 = rect
        blk = {"x0": c0 * 135, "x1": (c1 + 1) * 135, "y0": (r0 + 1) * 120, "y1": min(1500, (r1 + 2) * 120)}   # px; placements stay above the IG zone
    sky = bool(rect) and rect[2] + 1 <= 3                                   # empty block entirely in the top rows
    out.append({"shot": i, "label": f["label"], "role": role, "empty": round(empty, 2), "block": round(frac, 2),
                "block_px": blk, "density": dens, "sky": sky})
for k, o in enumerate(out):                                                  # rhythm: compare with neighbours
    nb = [out[j]["density"] for j in (k - 1, k + 1) if 0 <= j < len(out) and out[j]["role"] not in ("card", "brand")]
    o["dip"] = bool(nb) and o["density"] < min(nb)
    big = o["block"] >= 0.18 or o["empty"] >= 0.28        # calibrated on a real review (straight walking shot, 13-15 s)
    filled = any(x.get("fill") and x.get("shot") == o["shot"] for x in spec.get("texts", []) + spec.get("graphics", []))
    if filled:
        o["verdict"] = "natural"; o["why"] = "already filled by space_fill (information added once; never refill)"
    elif o["role"] in ("hook", "arrival", "card", "brand", "turn") or not big or o["sky"]:
        o["verdict"] = "natural"
        o["why"] = {"hook": "space frames the promise", "arrival": "space isolates the destination", "card": "designed card",
                    "brand": "brand field", "turn": "the turn itself is the information"}.get(o["role"], "sky / small calm area" if o["sky"] or not big else "")
    elif o["density"] <= 3:
        o["verdict"] = "dead"; o["why"] = f"{o['block']:.0%} of the safe area is an empty block in a {o['role']} shot" + (" — a dip in the density curve" if o["dip"] else "")
    else:
        o["verdict"] = "natural"; o["why"] = "enough information already"
json.dump(out, open(os.path.join(Q, "space.json"), "w"), ensure_ascii=False, indent=1)
md = [f"# Negative space — {name}", "", "| shot | role | empty | largest block | density | verdict | why |", "|---|---|---|---|---|---|---|"]
md += [f"| {o['label']} | {o['role']} | {o['empty']:.0%} | {o['block']:.0%} | {o['density']} | {o['verdict']} | {o['why']} |" for o in out]
md += ["", "density curve: " + " ".join(str(o["density"]) for o in out)]
open(os.path.join(Q, "space.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md[2:]))
