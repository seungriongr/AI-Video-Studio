"""Create the frozen style base draft (<scratch>/drafts/<base_draft>) that build.py clones from.
usage:
  python3 -I make_base.py --from "<CapCut draft name>"   REAL use: copy one of YOUR CapCut drafts (read-only) as the base.
        Make it once in CapCut: a new project with 2 video clips, 2 text boxes and 1 sticker (any), saved/closed.
  python3 -I make_base.py --synthetic                     TESTS/CI only: structural template from tests/fixtures
        (no media, no effects; drafts built from it are for automated checks, not for opening in CapCut).
Never modifies the source draft. Refuses to overwrite an existing base unless --replace."""
import json, os, runpy, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
C = runpy.run_path(os.path.join(HERE, "studio_config.py"))["load"]()
a = sys.argv[1:]
dst = C["base"]
if os.path.exists(dst):
    if "--replace" not in a: sys.exit(f"base exists: {dst} (use --replace)")
    shutil.rmtree(dst)
os.makedirs(C["drafts"], exist_ok=True)
if "--synthetic" in a:
    src = os.path.join(C["repo"], "tests", "fixtures", "synthetic_base")
elif "--from" in a:
    src = os.path.join(C["capcut_projects"], a[a.index("--from") + 1])
else:
    sys.exit(__doc__)
if not os.path.isfile(os.path.join(src, "draft_info.json")): sys.exit(f"not a CapCut 9.x draft (no draft_info.json): {src}")
j = json.load(open(os.path.join(src, "draft_info.json")))
need = {"video": 2, "text": 2, "sticker": 1}
have = {}
for t in j["tracks"]:
    have[t["type"]] = max(have.get(t["type"], 0), len(t["segments"]))
miss = [f"{k} ≥{v} (has {have.get(k, 0)})" for k, v in need.items() if have.get(k, 0) < v]
if miss: sys.exit("base draft needs one track each of: " + ", ".join(miss))
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.bak", ".locked", "*.tmp"))
mp = os.path.join(dst, "draft_meta_info.json")
m = json.load(open(mp)) if os.path.exists(mp) else {}
m.update(draft_fold_path=dst, draft_root_path=C["drafts"], draft_name=C["base_draft"])
json.dump(m, open(mp, "w"), ensure_ascii=False)
open(os.path.join(dst, ".avs_base_source"), "w").write("synthetic\n" if "--synthetic" in a else f"capcut:{a[a.index('--from') + 1]}\n")
print(f"base ready: {dst}  ({'synthetic: tests only' if '--synthetic' in a else 'from your CapCut draft'})")
