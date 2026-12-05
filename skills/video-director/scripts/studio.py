#!/usr/bin/env python3
"""Project state, next step, cost log, draft cleanup and cached footage analysis (3.4.0).

The state of a project is DERIVED FROM FILES ON DISK (specs, voice files, drafts, QA reports, installed drafts), never
from what anyone claims, so `status` is always true and works for projects made before this tool existed.
<project>/project.json only keeps what files cannot show: the cost log and open questions.

usage (P = a project folder, e.g. <workspace>/Projects/2026-12-05_place):
  studio.py status  <P> [--all]            stage table of the newest version per language+concept (--all: every one)
  studio.py next    <P>                    the next step of every unfinished version, with the command to run
  studio.py resume  <P>                    status + next + open questions + cost summary (start of a session)
  studio.py log     <P> <kind> <n> [note]  cost log; kind: minutes | rebuild | tts_credits | intervention
  studio.py open    <P> <question…>        record an open question for the user;  studio.py close <P> <index>
  studio.py analyse <P> <footage>          footage analysis, cached by the footage's SHA-1 (re-used across projects)
  studio.py drafts  [--stem S]             list the drafts this tool made in <scratch>/drafts (installed or not)
  studio.py clean   --plan NAME|GLOB…      write a cleanup plan (nothing is moved yet) and print it
  studio.py clean   --apply <plan.json>    move exactly the planned drafts to <scratch>/trash/<stamp>/ (no deletion)
Never touches CapCut's own draft folder, the base draft, footage or project files.
"""
import datetime, fnmatch, glob, hashlib, json, os, re, runpy, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
C = runpy.run_path(os.path.join(HERE, "studio_config.py"))["load"]()
AUDIO = (".wav", ".m4a", ".mp3", ".aiff")
KINDS = ("minutes", "rebuild", "tts_credits", "intervention")
STAGES = ["footage", "analysis", "plan", "spec", "narration", "script", "voice", "rows_srt", "voice_spec", "draft", "qa",
          "installed", "review"]

# ---------- pure helpers (unit-tested) ----------
def stems_of(spec_names):
    """spec file names -> version stems: 'TW_map_v7_voice.json' and 'TW_map_v7.json' -> 'TW_map_v7'."""
    out = []
    for n in sorted(spec_names):
        s = re.sub(r"\.json$", "", os.path.basename(n))
        s = re.sub(r"_(voice|L|S|layout|space)$", "", s)
        if s not in out: out.append(s)
    return out

def latest_only(stems):
    """keep, per <LANG>_<concept>, only the stems of the highest version number (all their variants)."""
    best = {}
    for s in stems:
        m = re.match(r"^(.+?)_v(\d+)(?:_|$)", s)
        if m: best[m.group(1)] = max(best.get(m.group(1), 0), int(m.group(2)))
    return [s for s in stems if not (m := re.match(r"^(.+?)_v(\d+)(?:_|$)", s)) or int(m.group(2)) == best[m.group(1)]]

def drafts_for(stem, names, prefix):
    """draft names made for a version: <prefix><Place>_<stem>[_variant]_<yyyymmdd>."""
    pat = re.compile(r"^" + re.escape(prefix) + r"[^/]*?_" + re.escape(stem) + r"(_[A-Za-z0-9]+)*_\d{8}$", re.I)   # case-insensitive: 'DEMO_v1' -> 'AVS_Demo_EN_demo_v1_…'
    return sorted(n for n in names if pat.match(n))

def stages(P, stem, drafts, installed, qa_dir):
    """{stage: detail or None} for one version, from files only."""
    j = lambda *a: os.path.join(P, *a)
    ex = lambda *a: os.path.exists(j(*a))
    voice = sorted(f for f in glob.glob(j("voice", stem + "*")) if f.lower().endswith(AUDIO) and "testvoice" not in f)
    mine = drafts_for(stem, drafts, C["draft_prefix"])
    inst = drafts_for(stem, installed, C["draft_prefix"])
    last = max(mine, key=lambda n: os.path.getmtime(os.path.join(C["drafts"], n)), default=None) if mine else None
    reps = [os.path.join(qa_dir, n, "report.json") for n in mine]
    reps = [r for r in reps if os.path.exists(r)]
    qa, qa_note = None, None
    if reps:                                                   # QA counts only for the newest draft of this version
        rp = max(reps, key=os.path.getmtime); c = json.load(open(rp)).get("counts", {})
        txt = f"{os.path.basename(os.path.dirname(rp))}: FAIL {c.get('FAIL', '?')} WARN {c.get('WARN', '?')}"
        if os.path.basename(os.path.dirname(rp)) == last and c.get("FAIL") == 0: qa = txt
        else: qa_note = ("newest draft not QA'd; last report " if os.path.basename(os.path.dirname(rp)) != last
                         else "FAILs open: ") + txt
    return {
        "footage": "footage.sha1" if ex("footage.sha1") else None,
        "analysis": "analysis/" if ex("analysis", "metrics.csv") else None,
        "plan": "plan.md" if ex("plan.md") else None,
        "spec": next((p for p in (f"specs/{stem}.json", f"work/{stem}.base.json") if ex(p)), None),
        "narration": f"voice/{stem}.narration.json" if ex("voice", stem + ".narration.json") else None,
        "script": f"voice/{stem}.txt" if ex("voice", stem + ".json") and ex("voice", stem + ".txt") else None,
        "voice": os.path.relpath(voice[-1], P) if voice else None,
        "rows_srt": next((os.path.relpath(f, P) for f in sorted(glob.glob(j("voice", stem + "*.rows.srt")))), None),
        "voice_spec": next((p for p in (f"specs/{stem}_voice.json", f"work/{stem}.voice.json") if ex(p)), None),
        "draft": last, "qa": qa,
        "installed": ", ".join(inst) if inst else None,
        "review": "review.md" if ex("review.md") else None,
        "_notes": {"qa": qa_note} if qa_note else {},
    }

NEXT = {
    "footage": "probe + protect: bin/probe_media <file>; (cd <workspace> && shasum Input/<file> > {P}/footage.sha1)",
    "analysis": "studio.py analyse {P} <workspace>/Input/<file>   (cached by footage hash) — then look at every sheet",
    "plan": "write {P}/plan.md: shot table, roles, CONFIRMED route facts, unknowns (ask the user for route facts)",
    "spec": "write the picture spec specs/{stem}.json (or work/{stem}.base.json) and validate_spec.py --files",
    "narration": "write voice/{stem}.narration.json from CONFIRMED facts only",
    "script": "voice_script.py <spec> voice/{stem}.narration.json voice/{stem}",
    "voice": "TTS: voice/{stem}.txt -> voice/{stem}.vrew.wav + .vrew.srt (docs/VREW_AUTOMATION.md); log tts_credits",
    "rows_srt": "srt_split.py voice/{stem}.vrew.srt voice/{stem}.json voice/{stem}.vrew.wav voice/{stem}.vrew.rows.srt",
    "voice_spec": "voice_fit.py <spec> voice/{stem}.json voice/{stem}.vrew.wav specs/{stem}_voice.json --srt <rows.srt>",
    "draft": "build.py <base> <drafts>/<prefix><Place>_{stem}_<yyyymmdd> specs/{stem}_voice.json; then check.py",
    "qa": "qa.py <drafts>/<draft> <lang> --no-loop --spec specs/{stem}_voice.json — look at the storyboard",
    "installed": "fix every FAIL, then (CapCut closed) install_draft.sh <draft> -> EXISTING_UNCHANGED",
    "review": "write {P}/review.md (FAIL/WARN/UNVERIFIED + evidence) and report to the user",
}

def next_step(st):
    """first missing stage (in pipeline order) or None when the version is complete."""
    return next((s for s in STAGES if not st.get(s)), None)

def plan_cleanup(patterns, names, base, installed):
    """(chosen, refused) for cleanup: only drafts this tool made; never the base draft; flags installed copies."""
    chosen, refused = [], []
    for n in sorted(names):
        if not any(fnmatch.fnmatchcase(n, p) for p in patterns): continue
        if n == base: refused.append((n, "base draft")); continue
        if not (n.startswith(C["draft_prefix"]) or n.startswith("_regress") or n.startswith("_cmp")):
            refused.append((n, f"not made by this tool (prefix {C['draft_prefix']})")); continue
        chosen.append({"name": n, "installed_copy_in_capcut": n in installed})
    return chosen, refused

def cost_summary(events):
    tot = {k: 0 for k in KINDS}
    for e in events: tot[e["kind"]] = tot.get(e["kind"], 0) + e["n"]
    return tot

# ---------- I/O ----------
def ls(d): return sorted(os.listdir(d)) if os.path.isdir(d) else []
def pj_path(P): return os.path.join(P, "project.json")
def load_pj(P):
    p = pj_path(P)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"schema": 1, "cost": [], "open": []}
def save_pj(P, d):
    tmp = pj_path(P) + ".tmp"; json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, pj_path(P))
def now(): return datetime.datetime.now().isoformat(timespec="seconds")

def project(P):
    P = os.path.abspath(os.path.expanduser(P))
    if not os.path.isdir(P): sys.exit(f"no project folder {P}")
    return P

def versions(P):
    sv = stems_of([f for f in ls(os.path.join(P, "specs")) if f.endswith(".json")] + [f[:-len(".base.json")] + ".json" for f in ls(os.path.join(P, "work"))
                                                  if f.endswith(".base.json")])
    sv += [s for s in stems_of(f[:-len(".narration.json")] for f in ls(os.path.join(P, "voice"))
                               if f.endswith(".narration.json")) if s not in sv]
    return sv

def table(P, everything=False):
    drafts, inst = ls(C["drafts"]), ls(C["capcut_projects"]); v = versions(P)
    return {s: stages(P, s, drafts, inst, C["qa"]) for s in (v if everything else latest_only(v))}

def cmd_status(P, everything=False):
    t = table(P, everything)
    if not t: print(f"{os.path.basename(P)}: no versions yet (no specs/ or voice/*.narration.json)"); return t
    print(f"{os.path.basename(P)} — {len(t)} version(s)")
    for s, st in t.items():
        done = sum(1 for k in STAGES if st[k])
        print(f"\n  {s}  [{done}/{len(STAGES)}]")
        for k in STAGES: print(f"    {'✓' if st[k] else '·'} {k:<10} {st[k] or st['_notes'].get(k, '')}")
    return t

def cmd_next(P, t=None):
    t = t if t is not None else table(P)
    if not t: print("next: footage → " + NEXT["footage"].format(P=P)); return
    for s, st in t.items():
        n = next_step(st)
        print(f"  {s}: " + ("complete" if n is None else f"{n} → " + NEXT[n].format(P=P, stem=s)))

def cmd_resume(P):
    t = cmd_status(P); print("\nNext:"); cmd_next(P, t); d = load_pj(P)
    if d["open"]: print("\nOpen questions for the user:"); [print(f"  [{i}] {q['q']}  ({q['t']})") for i, q in enumerate(d["open"])]
    tot = cost_summary(d["cost"])
    print("\nCost so far: " + ", ".join(f"{k} {v:g}" for k, v in tot.items()) + f"  ({len(d['cost'])} log entries)")

def cmd_log(P, kind, n, note):
    if kind not in KINDS: sys.exit(f"kind must be one of {', '.join(KINDS)}")
    d = load_pj(P); d["cost"].append({"t": now(), "kind": kind, "n": float(n), "note": note}); save_pj(P, d)
    print(f"logged {kind} {float(n):g}; totals: {cost_summary(d['cost'])}")

def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def cmd_analyse(P, footage):
    footage = os.path.abspath(os.path.expanduser(footage)); key = sha1(footage)
    cache = os.path.join(C["scratch"], "analysis_cache", key); out = os.path.join(P, "analysis")
    if not os.path.exists(os.path.join(cache, "done")):
        tmp = cache + ".partial"                              # a run that was interrupted leaves only .partial
        if os.path.isdir(tmp): shutil.rmtree(tmp)
        os.makedirs(tmp)
        r = subprocess.run([os.path.join(HERE, "bin", "analyze_video"), footage, tmp, "0.5", "2"], capture_output=True, text=True)
        if r.returncode: sys.exit(f"FAIL analyze_video: {(r.stdout + r.stderr)[-400:]}")
        r = subprocess.run([os.path.join(HERE, "bin", "pan_track"), footage, "0.5"], capture_output=True, text=True)
        if r.returncode: sys.exit(f"FAIL pan_track: {(r.stdout + r.stderr)[-400:]}")
        open(os.path.join(tmp, "pan.csv"), "w").write(r.stdout)
        json.dump({"footage": os.path.basename(footage), "sha1": key, "made": now()}, open(os.path.join(tmp, "done"), "w"))
        os.replace(tmp, cache); hit = False
    else: hit = True
    os.makedirs(out, exist_ok=True); copied, kept = 0, 0
    for f in ls(cache):
        if f == "done": continue
        dst = os.path.join(out, f)
        if os.path.exists(dst): kept += 1; continue           # never overwrite a project's own analysis files
        shutil.copy2(os.path.join(cache, f), dst); copied += 1
    print(f"{'cache hit' if hit else 'analysed'} {key[:12]} -> {out}: {copied} file(s) copied, {kept} existing kept")

def cmd_drafts(stem=None):
    inst = set(ls(C["capcut_projects"])); rows = []
    for n in ls(C["drafts"]):
        if stem and f"_{stem}" not in n: continue
        p = os.path.join(C["drafts"], n)
        if not os.path.isdir(p): continue
        mb = sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(p) for f in fs) / 1e6
        tag = "BASE" if n == C["base_draft"] else "installed" if n in inst else ""
        rows.append((n, mb, datetime.date.fromtimestamp(os.path.getmtime(p)).isoformat(), tag))
    for n, mb, d, tag in rows: print(f"  {n:<58} {mb:8.1f} MB  {d}  {tag}")
    print(f"{len(rows)} draft(s) in {C['drafts']}, {sum(r[1] for r in rows):.0f} MB")

def cmd_clean(args):
    names, inst = ls(C["drafts"]), set(ls(C["capcut_projects"]))
    if args[:1] == ["--plan"] and len(args) > 1:
        chosen, refused = plan_cleanup(args[1:], names, C["base_draft"], inst)
        for n, why in refused: print(f"  refused {n}: {why}")
        if not chosen: print("nothing to clean"); return
        os.makedirs(C["backup"], exist_ok=True)
        p = os.path.join(C["backup"], f"clean_plan_{datetime.datetime.now():%Y%m%d-%H%M%S}.json")
        json.dump({"made": now(), "drafts_dir": C["drafts"], "drafts": chosen}, open(p, "w"), ensure_ascii=False, indent=1)
        for c in chosen: print(f"  plan: {c['name']}" + ("   (a copy is installed in CapCut; that copy is NOT touched)" if c["installed_copy_in_capcut"] else ""))
        print(f"{len(chosen)} draft(s) planned -> {p}\nNothing moved. After the user confirms: studio.py clean --apply {p}")
    elif args[:1] == ["--apply"] and len(args) == 2:
        plan = json.load(open(args[1]))
        if os.path.realpath(plan["drafts_dir"]) != os.path.realpath(C["drafts"]): sys.exit("plan is for another drafts folder")
        T = os.path.join(C["scratch"], "trash", datetime.datetime.now().strftime("%Y%m%d-%H%M%S")); moved = 0
        for c in plan["drafts"]:
            n = c["name"]; src = os.path.join(C["drafts"], n)
            ok, _ = plan_cleanup([n], [n], C["base_draft"], set())
            if not ok or "/" in n or not os.path.isdir(src): print(f"  skip {n}"); continue
            os.makedirs(T, exist_ok=True); shutil.move(src, os.path.join(T, n)); moved += 1
        print(f"moved {moved} draft(s) to {T} (delete that folder yourself when sure; nothing was deleted)")
    else: sys.exit(__doc__)

def main(a):
    if len(a) < 1: sys.exit(__doc__)
    c = a[0]
    if c == "drafts": return cmd_drafts(a[2] if a[1:2] == ["--stem"] and len(a) > 2 else None)
    if c == "clean": return cmd_clean(a[1:])
    if len(a) < 2: sys.exit(__doc__)
    P = project(a[1])
    if c == "status": cmd_status(P, "--all" in a)
    elif c == "next": cmd_next(P)
    elif c == "resume": cmd_resume(P)
    elif c == "log" and len(a) >= 4: cmd_log(P, a[2], a[3], " ".join(a[4:]))
    elif c == "open" and len(a) >= 3:
        d = load_pj(P); d["open"].append({"t": now(), "q": " ".join(a[2:])}); save_pj(P, d); print(f"open questions: {len(d['open'])}")
    elif c == "close" and len(a) == 3:
        d = load_pj(P); q = d["open"].pop(int(a[2])); d.setdefault("closed", []).append(dict(q, closed=now())); save_pj(P, d)
        print(f"closed: {q['q']}")
    elif c == "analyse" and len(a) == 3: cmd_analyse(P, a[2])
    else: sys.exit(__doc__)

if __name__ == "__main__": main(sys.argv[1:])
