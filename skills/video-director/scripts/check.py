"""Integrity check for a built draft (read-only). Exit code 1 if any problem.

Checks: total <= max seconds, Timelines mirror identical, every segment's material/ref exists,
no overlaps on any track, media files exist, source ranges inside media, effect/sticker/animation
resource paths exist in the CapCut cache, no duplicate material ids, canvas 1080x1920,
draft_meta paths point at the draft's own folder.
usage: python3 -I check.py <draft_dir> [max_sec=35]   (pass the spec's max_sec for longer formats)
"""
import collections, json, os, sys

d = sys.argv[1]; MAX = float(sys.argv[2]) if len(sys.argv) > 2 else 35
if not 0 < MAX <= 180: sys.exit("max_sec must be >0 and <=180")
j = json.load(open(os.path.join(d, "draft_info.json")))
meta = json.load(open(os.path.join(d, "draft_meta_info.json")))
probs, notes = [], []
US = 1e6
if j["duration"] <= 0: probs.append("nonpositive draft duration")
if j["duration"] > MAX * US: probs.append(f"too long: {j['duration'] / US:.1f}s > {MAX}s")
cc = j.get("canvas_config", {})
if (cc.get("width"), cc.get("height")) != (1080, 1920): probs.append(f"canvas {cc.get('width')}x{cc.get('height')}, expected 1080x1920")
mp = os.path.join(d, "Timelines", j["id"], "draft_info.json")
if os.path.exists(mp) and json.load(open(mp)) != j: probs.append("Timelines mirror differs from draft_info.json")
if os.path.realpath(meta.get("draft_fold_path", "")) != os.path.realpath(d): probs.append(f"meta draft_fold_path points elsewhere: {meta.get('draft_fold_path')}")

ids = collections.Counter(m["id"] for l in j["materials"].values() if isinstance(l, list) for m in l if isinstance(m, dict) and "id" in m)
dups = [k for k, v in ids.items() if v > 1]
if dups: probs.append(f"duplicate material ids: {dups}")
mats = {m["id"]: (k, m) for k, l in j["materials"].items() if isinstance(l, list) for m in l if isinstance(m, dict) and "id" in m}

for ti, t in enumerate(j["tracks"]):
    segs = sorted(t["segments"], key=lambda s: s["target_timerange"]["start"])
    for a, b in zip(segs, segs[1:]):
        if a["target_timerange"]["start"] + a["target_timerange"]["duration"] > b["target_timerange"]["start"]:
            probs.append(f"track {ti} ({t['type']}): overlap at {b['target_timerange']['start'] / US:.2f}s")
    for s in segs:
        tr = s["target_timerange"]
        if tr["start"] < 0 or tr["duration"] <= 0 or tr["start"] + tr["duration"] > j["duration"]:
            probs.append(f"track {ti}: invalid target range {tr}")
        sr = s.get("source_timerange") or {}
        if sr and (sr["start"] < 0 or sr["duration"] <= 0): probs.append(f"track {ti}: invalid source range {sr}")
        for r in [s["material_id"]] + s.get("extra_material_refs", []):
            if r not in mats: probs.append(f"track {ti}: missing material {r}")
        k, m = mats.get(s["material_id"], (None, {}))
        if k in ("videos", "audios"):
            if not os.path.isfile(m.get("path", "")): probs.append(f"media missing: {m.get('path')}")
            sr = s.get("source_timerange") or {}
            if sr and sr["start"] + sr["duration"] > m.get("duration", 0) + 1000:
                probs.append(f"track {ti}: source {sr['start'] / US:.2f}+{sr['duration'] / US:.2f}s beyond media {m.get('duration', 0) / US:.2f}s")
for k in ("effects", "stickers", "transitions"):
    for m in j["materials"].get(k, []):
        if m.get("path") and not os.path.exists(m["path"]): probs.append(f"{k} resource not in cache: {m.get('name')} {m['path']}")
for m in j["materials"].get("material_animations", []):
    for a in m.get("animations", []):
        if a.get("path") and not os.path.exists(a["path"]): probs.append(f"animation resource not in cache: {a['path']}")
for t in j["materials"].get("texts", []):
    c = json.loads(t["content"])
    for s in c["styles"]:
        fp = s.get("font", {}).get("path")
        if fp and not os.path.exists(fp): probs.append(f"font missing: {fp}")

kinds = collections.Counter(t["type"] for t in j["tracks"])
notes.append(f"{j['duration'] / US:.1f}s, tracks {dict(kinds)}")
print(("OK  " if not probs else "FAIL ") + os.path.basename(d.rstrip("/")) + " — " + "; ".join(notes))
for p in probs: print("  -", p)
sys.exit(1 if probs else 0)
