"""AI Video Studio configuration — the ONLY place that knows machine paths and the brand profile.

Lookup: $AVS_CONFIG, else ~/.config/ai-video-studio/studio.json (created by install.sh from config/studio.example.json).
Every script loads it with:  C = runpy.run_path(os.path.join(HERE, "studio_config.py"))["load"]()
Shell:                       eval "$(python3 -I studio_config.py --shell)"   (exports AVS_* variables)

Keys (all paths may use ~):
  workspace          your studio: Input/ Projects/ Brand/ Reference/ Output/ Backup/
  scratch            build/test area: drafts/ (test drafts + base), qa/, qa_cache/, backup/, fixtures/, library/
  capcut_projects    CapCut's real draft folder (install target; read-only for everything else)
  media_dir          MUST be inside ~/Movies: CapCut is sandboxed and can only read ~/Movies + user-opened files
  draft_prefix       prefix of every draft this tool creates (install_draft.sh refuses other names)
  base_draft         name of the frozen style base inside <scratch>/drafts (made by make_base.py)
  profile            brand profile folder: brand.json, verified.json, feedback.md (see profiles/default)
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEFAULTS = {
    "workspace": "~/AI-Video-Studio-Workspace",
    "scratch": "~/AI-Video-Studio-Workspace/.scratch",
    "capcut_projects": "~/Movies/CapCut/User Data/Projects/com.lveditor.draft",
    "media_dir": "~/Movies/AI-Video-Studio-Media",
    "draft_prefix": "AVS_",
    "base_draft": "AVS_BASE",
    "profile": os.path.join(REPO, "profiles", "default"),
}

def config_path():
    return os.path.expanduser(os.environ.get("AVS_CONFIG") or "~/.config/ai-video-studio/studio.json")

def load():
    c = dict(DEFAULTS)
    p = config_path()
    if os.path.exists(p):
        c.update(json.load(open(p, encoding="utf-8")))
    for k in ("workspace", "scratch", "capcut_projects", "media_dir", "profile"):
        v = os.path.expanduser(c[k])
        c[k] = os.path.abspath(v if os.path.isabs(v) else os.path.join(REPO, v))
    s = c["scratch"]
    c.update(drafts=os.path.join(s, "drafts"), qa=os.path.join(s, "qa"), qa_cache=os.path.join(s, "qa_cache"),
             backup=os.path.join(s, "backup"), fixtures=os.path.join(s, "fixtures"), library=os.path.join(s, "library"),
             base=os.path.join(s, "drafts", c["base_draft"]), regress=os.path.join(s, "regress"),
             brand_dir=os.path.join(c["workspace"], "Brand"), config_file=p, repo=REPO)
    bp = os.path.join(c["profile"], "brand.json")
    c["brand"] = json.load(open(bp, encoding="utf-8")) if os.path.exists(bp) else {}
    vp = os.path.join(c["profile"], "verified.json")
    c["verified_file"] = vp
    return c

if __name__ == "__main__":
    c = load()
    if "--shell" in sys.argv:
        for k in ("workspace", "scratch", "capcut_projects", "media_dir", "draft_prefix", "base_draft", "profile",
                  "drafts", "qa", "backup", "fixtures", "library", "base", "config_file", "repo"):
            print(f"AVS_{k.upper()}={json.dumps(str(c[k]))}")
    else:
        print(json.dumps({k: v for k, v in c.items()}, ensure_ascii=False, indent=1))
