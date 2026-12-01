"""Make every media file of a draft readable by CapCut (sandboxed app), called by install_draft.sh on the staging copy.
CapCut's sandbox can read ~/Movies (entitlement assets.movies.read-write) and files the user once opened in CapCut;
anything else (project voice files, test fixtures, new footage) shows as "미디어 분실 / media missing".
For each video/audio material outside ~/Movies: APFS-clone it (cp -c: instant, no extra space, the original is never
touched) to <media_dir>/<key>_<name> (studio_config.py, inside ~/Movies), rewrite the path in draft_info.json, the Timelines mirror and the
media list in draft_meta_info.json. Stale media-list entries whose file no longer exists are dropped (they came from
the base template). Writes <draft>/avs_media_map.json (original -> staged).
usage: python3 -I stage_media.py <draft_dir>"""
import hashlib, json, os, runpy, subprocess, sys
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

d = os.path.abspath(sys.argv[1])
MOV = os.path.realpath(os.path.expanduser("~/Movies"))
LIB = C["media_dir"]; os.makedirs(LIB, exist_ok=True)
if not os.path.realpath(LIB).startswith(MOV + os.sep): sys.exit(f"media_dir must be inside ~/Movies (CapCut sandbox): {LIB}")
mp, cache = {}, {}

def stage(p):
    if not p or p in cache: return cache.get(p, p)
    rp = os.path.realpath(p)
    if rp.startswith(MOV + os.sep) or not os.path.isfile(rp):
        cache[p] = p; return p
    st = os.stat(rp)
    key = hashlib.sha1(f"{rp}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:10]
    dst = os.path.join(LIB, f"{key}_{os.path.basename(rp)}")
    if not os.path.exists(dst):
        tmp = dst + ".part"
        subprocess.run(["cp", "-c", rp, tmp], check=True)       # APFS clone; falls back to a real copy elsewhere
        os.replace(tmp, dst)
    if os.path.getsize(dst) != st.st_size: sys.exit(f"stage_media: size mismatch for {dst}")
    cache[p] = dst; mp[p] = dst; return dst

def wjson(p, j):
    t = p + ".w"; json.dump(j, open(t, "w"), ensure_ascii=False, separators=(",", ":")); os.replace(t, p)

info = os.path.join(d, "draft_info.json"); j = json.load(open(info))
for k in ("videos", "audios"):
    for m in j["materials"].get(k, []):
        if m.get("path"): m["path"] = stage(m["path"])
wjson(info, j)
mirror = os.path.join(d, "Timelines", str(j.get("id")), "draft_info.json")
if os.path.exists(mirror): wjson(mirror, j)
metap = os.path.join(d, "draft_meta_info.json"); meta = json.load(open(metap)); dropped = []
for g in meta.get("draft_materials", []):
    keep = []
    for v in g.get("value", []):
        fp = v.get("file_Path")
        if fp:
            if not os.path.exists(fp): dropped.append(fp); continue
            v["file_Path"] = stage(fp)
        keep.append(v)
    g["value"] = keep
wjson(metap, meta)
json.dump({"staged": mp, "dropped_stale_media_list_entries": dropped}, open(os.path.join(d, "avs_media_map.json"), "w"),
          ensure_ascii=False, indent=1)
print(f"media staged: {len(mp)} file(s) -> {LIB}" + (f"; dropped {len(dropped)} stale media-list entr{'y' if len(dropped) == 1 else 'ies'}" if dropped else ""))
