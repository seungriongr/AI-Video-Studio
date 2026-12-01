"""List CapCut resources already downloaded on this Mac (read-only scan of the user's real drafts).
Only names printed here can be used in a spec (fx / arrow.name / stickers[].name / transition / anim).
usage: python3 -I scan_library.py [library_dir]
"""
import runpy, json, os, sys
C0 = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()
D = sys.argv[1] if len(sys.argv) > 1 else C0["capcut_projects"]
found, audio = {}, []
for d in sorted(os.listdir(D)):
    p = os.path.join(D, d, "draft_info.json")
    if d.startswith(C0["draft_prefix"]) or not os.path.exists(p): continue
    try: j = json.load(open(p))
    except Exception: continue
    for k in ("effects", "stickers", "transitions"):
        for m in j["materials"].get(k, []):
            if m.get("name") and os.path.exists(m.get("path", "")):
                found.setdefault((k, m.get("type", "")), {}).setdefault(m["name"], d)
    for m in j["materials"].get("material_animations", []):
        for a in m.get("animations", []):
            if os.path.exists(a.get("path", "")):
                found.setdefault(("animations", m["type"]), {}).setdefault("anim:" + m["type"] + ":" + a["type"], d)
    if any(t["type"] == "audio" and t["segments"] for t in j["tracks"]): audio.append(d)
for (k, typ), names in sorted(found.items()):
    print(f"== {k} / {typ}: {len(names)}")
    for n, d in names.items(): print(f"   {n}    (from draft {d})")
print("== audio template:", ", ".join(audio) if audio else "NONE (add music to any draft once to enable spec.music)")
if not any(k == "transitions" for k, _ in found): print("== transitions: NONE yet (apply a few in any draft once to enable shots[].transition)")
