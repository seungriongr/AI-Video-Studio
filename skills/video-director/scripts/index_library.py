"""Local resource index: what CapCut resources exist on THIS Mac, their real ids, previews and verification status.
Incremental: re-reads only drafts whose draft_info.json changed since the last run (cache in library_cache.json).
Writes <scratch>/library/library.json (machine) and library.md (human). Read-only on CapCut data.
usage: python3 -I index_library.py [--full]
Status comes from <profile>/verified.json (edit it after the user confirms how something looks):
  verified   = seen correct in CapCut by the user
  unreviewed = used in a delivered draft, user has not commented yet
  unverified = present on this Mac, never used by us
Licences: effects/stickers/fonts bundled with or downloaded by CapCut are usable inside CapCut projects per
CapCut's terms; music harvested from drafts has UNKNOWN licence -> never use in a published video without the
user confirming the licence (status stays 'licence-unknown')."""
import runpy, glob, json, os, sys
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "references")
DRAFTS = C["capcut_projects"]
SYSFONT = "/Applications/CapCut.app/Contents/Resources/Font/SystemFont"
os.makedirs(C["library"], exist_ok=True)
CACHE = os.path.join(C["library"], "library_cache.json")
full = "--full" in sys.argv

cache = {} if full or not os.path.exists(CACHE) else json.load(open(CACHE))
verified = json.load(open(C["verified_file"])) if os.path.exists(C["verified_file"]) else {}
NATIVE = verified.get("arrow_native", {})

def preview(path):
    if not os.path.isdir(path): return None
    for pat in ("singleImage.png", "cover_icon.png", "final.gif", "*.png", "*.webp", "*.gif"):
        hits = sorted(glob.glob(os.path.join(path, "**", pat), recursive=True))
        if hits: return hits[0]
    return None

for d in sorted(os.listdir(DRAFTS)) if os.path.isdir(DRAFTS) else []:
    p = os.path.join(DRAFTS, d, "draft_info.json")
    if not os.path.exists(p): continue
    mt = os.path.getmtime(p)
    if cache.get(d, {}).get("mtime") == mt: continue
    try: j = json.load(open(p))
    except Exception: continue
    items = []
    M = j.get("materials", {})
    for k in ("effects", "stickers", "transitions"):
        for m in M.get(k, []):
            if m.get("name") and os.path.exists(m.get("path", "")):
                items.append({"name": m["name"], "kind": {"effects": m.get("type", "effect"), "stickers": "sticker", "transitions": "transition"}[k],
                              "resource_id": m.get("effect_id") or m.get("resource_id") or "", "path": m["path"], "preview": preview(m["path"])})
    for m in M.get("material_animations", []):
        for a in m.get("animations", []):
            if os.path.exists(a.get("path", "")):
                items.append({"name": f"anim:{m['type']}:{a['type']}", "kind": "animation", "resource_id": a.get("resource_id", a.get("id", "")),
                              "path": a["path"], "preview": None})
    for m in M.get("texts", []):
        try: st = json.loads(m.get("content", "{}")).get("styles", [])
        except Exception: st = []
        for s in st:
            fp = (s.get("font") or {}).get("path")
            if fp and os.path.exists(fp): items.append({"name": os.path.basename(fp), "kind": "font", "resource_id": "", "path": fp, "preview": None})
    for m in M.get("audios", []):   # our own voice-overs / test tones are not music resources
        if "/voice/" in m.get("path", "") or m.get("path", "").startswith(C["media_dir"]) or "testvoice" in m.get("path", "") or "test_music" in m.get("path", ""): continue
        if os.path.exists(m.get("path", "")):
            items.append({"name": m.get("name") or os.path.basename(m["path"]), "kind": "music", "resource_id": m.get("music_id", ""),
                          "path": m["path"], "durationUs": m.get("duration"), "preview": None})
    cache[d] = {"mtime": mt, "items": items, "is_ours": d.startswith(C["draft_prefix"])}
for d in [d for d in cache if not os.path.exists(os.path.join(DRAFTS, d))]: del cache[d]
json.dump(cache, open(CACHE, "w"), ensure_ascii=False)

lib = {}
for d, c in sorted(cache.items()):
    for it in c["items"]:
        key = it["kind"] + ":" + it["name"]
        e = lib.setdefault(key, dict(it, drafts=[], used_by_us=False))
        e["drafts"].append(d)
        if c["is_ours"]: e["used_by_us"] = True
        else: e["harvestable"] = True          # build.py only harvests from drafts not made by this tool
for f in sorted(glob.glob(SYSFONT + "/*.tt[fc]")):
    lib.setdefault("font:" + os.path.basename(f), {"name": os.path.basename(f), "kind": "font", "resource_id": "", "path": f,
                                                   "preview": None, "drafts": [], "used_by_us": False, "harvestable": True, "builtin": True})
for k, e in lib.items():
    e["drafts"] = sorted(set(e["drafts"]))[:5]
    v = verified["status"].get(e["name"])
    e["status"] = v or ("licence-unknown" if e["kind"] == "music" else "unreviewed" if e["used_by_us"] else "unverified")
    if e["name"] in NATIVE: e["arrow_native"] = NATIVE[e["name"]]
    e["note"] = verified.get("notes", {}).get(e["name"], "")
out = {"generated_from": DRAFTS, "count": len(lib), "items": dict(sorted(lib.items()))}
json.dump(out, open(os.path.join(C["library"], "library.json"), "w"), ensure_ascii=False, indent=1)

order = ["text_effect", "sticker", "animation", "transition", "font", "music"]
md = ["# Local resource index (generated by scripts/index_library.py — do not edit by hand)", "",
      "Status: **verified** = user saw it correct in CapCut · unreviewed = shipped, no comment yet · unverified = never used · licence-unknown = music, ask first.",
      "Usable by build.py only if `harvestable` (exists in a draft not made by this tool) or a built-in font.", ""]
for kind in order + sorted({e["kind"] for e in lib.values()} - set(order)):
    rows = [e for e in lib.values() if e["kind"] == kind]
    if not rows: continue
    md += [f"## {kind} ({len(rows)})", "", "| name | id | status | harvestable | native dir | note |", "|---|---|---|---|---|---|"]
    for e in sorted(rows, key=lambda e: e["name"]):
        md.append(f"| {e['name']} | {e['resource_id']} | {e['status']} | {'yes' if e.get('harvestable') else 'no'} | {e.get('arrow_native', '')} | {e['note']} |")
    md.append("")
open(os.path.join(C["library"], "library.md"), "w").write("\n".join(md))
print(f"indexed {len(lib)} resources ({sum(1 for e in lib.values() if e['status']=='verified')} verified) -> {C['library']}/library.json, library.md")
