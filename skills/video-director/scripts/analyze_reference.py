"""Reference-video analysis: measure, then let the director (Claude) judge. Learn the aesthetic and production
logic — never copy the content. Read-only on the source.
usage: python3 -I analyze_reference.py <video> <out_dir>
Produces in <out_dir>:
  scan.json            raw samples (ref_scan)
  shots_sheet.jpg      one frame per detected shot (frames_sheet) — LOOK at it
  measured.md          numbers: shots & rhythm, on-screen text lines with timing/position/size tiers,
                       colour palette, brightness/saturation, audio envelope, opening/ending facts
  breakdown.md         the 12-dimension template pre-filled with the measurements; finish the judgement fields
                       (镜头语言/构图/动画/转场/音乐风格/what to learn/what NOT to copy) after viewing the sheet
Then add the learnings to references/styles/ (new style or variant) and log the reference in <workspace>/Reference/README.md."""
import json, os, re, statistics as st, subprocess, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__)); BIN = os.path.join(HERE, "bin")
src, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True)
probe = json.loads(subprocess.run([os.path.join(BIN, "probe_media"), src], capture_output=True, text=True, check=True).stdout)
scan_p = os.path.join(out, "scan.json")
if not os.path.exists(scan_p):
    with open(scan_p, "w") as fh: subprocess.run([os.path.join(BIN, "ref_scan"), src, "0.25"], stdout=fh, check=True)
S = json.load(open(scan_p)); sm = S["samples"]; dur = S["duration"]

# ---- shots: cut = frame diff spike well above the local median ----
d = [x["diff"] for x in sm]
# handheld walking has a high diff baseline -> a cut is a spike against its 4 neighbours
cuts = [0.0]
for i in range(1, len(sm)):
    nb = [d[k] for k in (i - 2, i - 1, i + 1, i + 2) if 0 < k < len(d)]
    if nb and d[i] > 45 and d[i] > 1.4 * st.mean(nb): cuts.append(sm[i]["t"])
cuts = [c for k, c in enumerate(cuts) if k == 0 or c - cuts[k - 1] >= 0.5]
shots = [(cuts[k], (cuts[k + 1] if k + 1 < len(cuts) else dur)) for k in range(len(cuts))]
lens = [b - a for a, b in shots]

# ---- on-screen text lines: group identical strings over time ----
lines, segs = {}, []
for x in sm:
    for tx in x["texts"]:
        s0 = tx["s"].strip()
        if len(s0) < 2: continue
        k = re.sub(r"\s+", "", s0)
        e = lines.get(k)
        if e is None or x["t"] - e["t1"] > 0.5:          # a new appearance after a gap = a new line
            e = {"s": s0, "t0": x["t"], "t1": x["t"], "y": [], "h": [], "x": []}; lines[k] = e; segs.append(e)
        e["t1"] = x["t"] + S["step"]; e["y"].append(tx["y"]); e["h"].append(tx["h"]); e["x"].append(tx["x"])
L = [dict(v, static=(max(v["y"]) - min(v["y"])) < 0.02, y=st.median(v["y"]), h=st.median(v["h"]), x=st.median(v["x"]), dur=v["t1"] - v["t0"]) for v in segs if v["t1"] - v["t0"] >= 0.5]
L.sort(key=lambda e: e["t0"])
def tier(h): return "XL title" if h >= 0.045 else "L headline" if h >= 0.028 else "M caption" if h >= 0.016 else "S small"
# signs in the footage tend to move/short-lived; overlays sit still: y spread small
for e in L:
    e["tier"] = tier(e["h"])

# ---- colour / light ----
pal = Counter()
for x in sm:
    for c in x["colors"]:
        h, p = c.split(":"); pal[h] += float(p.rstrip("%"))
tot = sum(pal.values()) or 1
palette = [(h, v / tot * 100) for h, v in pal.most_common(8)]
bri = st.mean(x["bri"] for x in sm); sat = st.mean(x["sat"] for x in sm)
env = S["audio_rms"]
loud = st.mean(env) if env else 0
quiet = sum(1 for v in env if v < 0.01) / len(env) if env else 1

# ---- shot sheet ----
mids = [round(a + min((b - a) / 2, 1.0), 2) for a, b in shots][:24]
subprocess.run([os.path.join(BIN, "frames_sheet"), src, os.path.join(out, "shots_sheet.jpg"), "270"] + [str(m) for m in mids],
               capture_output=True)

m = [f"# Measured — {os.path.basename(src)}", "",
     f"- {probe['width']}×{probe['height']}, {dur:.2f}s, {probe.get('fps', 0):.0f} fps, audio: {'yes' if probe.get('hasAudio') else 'no'}",
     f"- **Shots**: {len(shots)} · avg {st.mean(lens):.2f}s · median {st.median(lens):.2f}s · shortest {min(lens):.2f}s · longest {max(lens):.2f}s",
     f"- **Cut times**: " + ", ".join(f"{c:.2f}" for c in cuts),
     f"- **Light**: brightness {bri:.2f} · saturation {sat:.2f} (0–1)",
     f"- **Palette** (share of frames): " + ", ".join(f"{h} {p:.0f}%" for h, p in palette),
     f"- **Audio**: mean RMS {loud:.3f}, quiet share {quiet:.0%} (" + ("continuous bed — music and/or voice" if quiet < 0.1 else "gaps — voice-led or silence") + ")",
     "", "## On-screen text (Vision OCR; static = overlay, moving = sign in footage)", "",
     "| t | dur | tier | y (0 top) | x | static | text |", "|---|---|---|---|---|---|---|"]
for e in L:
    m.append(f"| {e['t0']:.2f} | {e['dur']:.1f} | {e['tier']} | {e['y']:.2f} | {e['x']:.2f} | {'yes' if e['static'] else 'no'} | {e['s'][:40]} |")
ov = [e for e in L if e["static"]]
tiers = Counter(e["tier"] for e in ov)
m += ["", f"- Overlay text lines: {len(ov)} · tiers {dict(tiers)} · first overlay at {ov[0]['t0']:.2f}s" if ov else "- No static overlay text found",
      ("- Overlay vertical bands: " + ", ".join(sorted({"%.1f" % (round(e["y"] * 10) / 10) for e in ov}))) if ov else ""]
open(os.path.join(out, "measured.md"), "w").write("\n".join(m) + "\n")

bd = f"""# Reference breakdown — {os.path.basename(src)}
Source / why it matters: (views, platform, who made it)
Measured facts: measured.md · Frames: shots_sheet.jpg

| Dimension | Observation (fill after viewing) | Measured |
|---|---|---|
| 开场吸引力 Hook (0–3 s) | | first overlay {ov[0]['t0']:.2f}s, first cut {cuts[1] if len(cuts) > 1 else dur:.2f}s |
| 镜头语言 Shot language (POV / follow / close-up) | | {len(shots)} shots |
| 构图 Composition (subject position, horizon, headroom) | | |
| 剪辑节奏 Rhythm | | avg shot {st.mean(lens):.2f}s, median {st.median(lens):.2f}s |
| 字幕层级 Caption hierarchy | | tiers {dict(tiers)} |
| 字体 Fonts / weights | | |
| 色彩 Colour & grade | | brightness {bri:.2f}, saturation {sat:.2f}, palette {', '.join(h for h, _ in palette[:4])} |
| 动画 Text / sticker animation | | |
| 转场 Transitions | | cuts only? (check sheet) |
| 音乐 / 配音 Music & voice | | RMS {loud:.3f}, quiet {quiet:.0%} |
| 结尾设计 Ending / CTA / loop | | last overlay: {(ov[-1]["s"][:30] if ov else "-")} |
| 信息密度 Info density | | {len(ov) / dur * 10:.1f} overlay lines per 10 s |

## What to learn (aesthetic + production logic)
-
## What NOT to copy (content, claims, brand assets, exact wording)
-
## Where it goes
- style file: references/styles/<style>.md (new style or variant) · log: <workspace>/Reference/README.md
"""
bp = os.path.join(out, "breakdown.md")
if not os.path.exists(bp): open(bp, "w").write(bd)
print(f"reference: {len(shots)} shots (avg {st.mean(lens):.2f}s), {len(ov)} overlay lines, palette {palette[0][0] if palette else '-'} -> {out}/measured.md, shots_sheet.jpg, breakdown.md")
