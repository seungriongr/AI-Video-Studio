"""Fill DEAD space (space.py verdict) with elements that carry information — locally, consistently, editable.
usage: python3 -I space_fill.py <spec.json> <built_draft_dir> <out_spec.json> [--graphics <dir>]
Needs <scratch>/qa/<draft>/space.json (run qa.py, then space.py). Natural negative space is never touched.

Per dead shot, chosen from what the shot IS (spec shots[i].role) and what comes next (spec "route"):
  straight / walk  -> route-trail motion (chevrons lighting up in sequence = consecutive PNG segments on a graphics
                      track) in the empty road block + "next landmark" chip (editable text) from the confirmed route
  approach         -> "next landmark" chip only (the turn arrow follows in the next shot)
Never: random stickers/effects, anything over faces/signs (the empty block already excludes them), facts not in "route".
Every added text/graphic is marked {"fill": true, "why": ...}. Writes <out_spec> + <out_spec>.space.md."""
import copy, json, os, runpy, sys
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

a = sys.argv[1:]
spec_p, draft, out_p = (os.path.abspath(x) for x in a[:3])
if os.path.exists(out_p): sys.exit(f"refusing: {out_p} exists")
GD = os.path.abspath(a[a.index("--graphics") + 1]) if "--graphics" in a else os.path.join(os.path.dirname(out_p), "..", "graphics", "space")
K = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "design_kit.py"))
name = os.path.basename(draft.rstrip("/"))
sp = json.load(open(os.path.join(C["qa"], name, "space.json")))
spec = json.load(open(spec_p)); out = copy.deepcopy(spec)
lang = spec.get("lang", "zh-TW")
NEXT = {"zh-TW": "下一個", "ja": "次は", "en": "Next"}[lang]
route = sorted(spec.get("route", []), key=lambda r: r["shot"])
spans, t = [], 0.0
for s in spec["shots"]: spans.append((t, s["dur"])); t += s["dur"]
log = []
for o in sp:
    if o["verdict"] != "dead" or not o.get("block_px"): continue
    i, b = o["shot"], o["block_px"]; role = spec["shots"][i].get("role", o["role"])
    nxt = next((r for r in route if r["shot"] > i), None)
    bx, bw = (b["x0"] + b["x1"]) / 2, b["x1"] - b["x0"]
    X = max(160, min(920, bx))                                              # keep inside margins
    added = []
    if nxt:
        label = f"{NEXT} · {nxt['landmark']}" + (f" {nxt['action']}" if nxt.get("action") else "")
        w = K["text_w"](label, 38) + 96
        chip_x = max(90, min(990 - w, X - w / 2)); chip_y = b["y0"] + 60
        png = K["render"](GD, f"next_{i}", K["next_chip"](chip_x, chip_y, w))
        out.setdefault("graphics", []).append({"png": png, "shot": i, "glayer": 2, "fill": True})
        out["texts"].append(K["T"](label, chip_x + 62, chip_y, 38, align="left", layer=5, hl=[nxt["landmark"]], shot=i,
                                   fill=True, why="space fill: tells the viewer what to look for next (confirmed route)"))
        added.append(f"chip '{label}'")
    if role in ("straight", "walk") and b["y1"] - b["y0"] >= 360:
        a0, d = spans[i]; n = max(3, int(d / 0.35)); step = d / n
        top, bot = b["y0"] + (150 if nxt else 60), b["y1"] - 40
        for k in range(n):
            png = K["render"](GD, f"trail_{i}_{k % 4}", K["chevron_trail"](X, top, bot, k % 4, size=170))
            out["graphics"].append({"png": png, "at": round(a0 + k * step, 3), "dur": round(step, 3), "glayer": 3, "fill": True})
        added.append(f"route-trail motion ({n} frames, keep straight)")
    if added: log.append(f"shot {i} ({role}, {o['why']}): " + " + ".join(added) + f" in block x{b['x0']}-{b['x1']} y{b['y0']}-{b['y1']}")
json.dump(out, open(out_p, "w"), ensure_ascii=False, indent=1)
open(out_p[:-5] + ".space.md", "w").write("# Space fill — " + os.path.basename(out_p) + "\n\n" + ("\n".join("- " + x for x in log) or "- nothing to fill (all negative space is natural)") + "\n")
print(f"space fill: {len(log)} shot(s)"); [print("  " + x) for x in log]
