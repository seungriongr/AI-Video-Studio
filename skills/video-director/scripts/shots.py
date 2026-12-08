#!/usr/bin/env python3
"""Shot-level working layer: intent, review notes, local redo and before/after — on top of the spec (no UI).

usage:
  shots.py sheet <spec.json> [--qa <qa_dir>] [--notes <notes.json>] [--out <sheet.md>]
      one row per shot: timeline, source range, speed, beat, intent, design intent, QA findings at that shot and the
      time-coded notes for it. Also writes <sheet>.json (the data a future visual review board would read).
  shots.py note <spec.json> <notes.json> <time_s> <good|fix|idea> "<text>"
      time-coded feedback ("at 12.5 s the face shows"): stored with the shot index and the source time it points at.
  shots.py diff <old_spec.json> <new_spec.json> [--only 3,7] [--before <draft_or_mp4> --after <draft_or_mp4> --out <dir>]
      which shots changed (footage, timing, texts, graphics, voice under that shot). With --only, exits 1 when a
      shot outside the list changed (a local redo must not disturb the rest). With --before/--after, renders a
      before/after sheet of the changed shots (motion previews of the two drafts, or two MP4s).

Optional spec fields per shot (advisory, never required, never a template):
  "beat":   what the shot does for the story — e.g. pain, promise, route, decision, arrival, service, relief, brand, gag
  "intent": the narrative goal in one line ("the viewer feels the rain and the weight of the suitcase")
  "design": the art-direction intent ("hold the sign un-covered; the yellow umbrella is the only accent")
  "id":     a stable name, so shots can be matched across versions even when shots are added or removed
"""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin")


def timeline(spec):
    t, out = 0.0, []
    for i, s in enumerate(spec["shots"]):
        out.append({"i": i, "id": s.get("id") or f"#{i}", "t0": round(t, 3), "t1": round(t + s["dur"], 3), "s": s})
        t += s["dur"]
    return out


def shot_at(spec, t):
    for x in timeline(spec):
        if x["t0"] <= t < x["t1"] + 1e-6: return x
    return timeline(spec)[-1]


def _span(o, tl):
    """time span of a text/graphic/voice item: explicit at/dur, or the shot(s) it belongs to"""
    if "at" in o: return o["at"], o["at"] + o.get("dur", 0)
    sh = o.get("shots") or ([o["shot"], o["shot"]] if "shot" in o else None)
    if sh is None: return None
    return tl[sh[0]]["t0"], tl[sh[1]]["t1"]


def _file_hash(p):
    try: return hashlib.sha1(open(p, "rb").read()).hexdigest()[:10]
    except OSError: return "missing"


def fingerprints(spec):
    """per shot: a hash of everything the viewer sees or hears during that shot"""
    tl = timeline(spec)
    items = [("text", o) for o in spec.get("texts", [])] + [("graphic", o) for o in spec.get("graphics", [])]
    items += [("voice", o) for o in (spec.get("voice") or {}).get("segments", [])]
    fp = {}
    for x in tl:
        sh = {k: v for k, v in x["s"].items() if k not in ("intent", "design", "beat", "why")}
        parts = [json.dumps(sh, sort_keys=True), f"{x['t1'] - x['t0']:.3f}"]
        for kind, o in items:
            sp = _span(o, tl)
            if not sp or sp[1] <= x["t0"] + 1e-6 or sp[0] >= x["t1"] - 1e-6: continue
            oo = {k: v for k, v in o.items() if k not in ("why",)}
            if kind == "graphic": oo["png"] = _file_hash(o.get("png", ""))
            # times relative to the shot start, so a shot that only moved in time is not "changed"
            if "at" in oo: oo["at"] = round(oo["at"] - x["t0"], 3)
            parts.append(kind + json.dumps(oo, sort_keys=True, ensure_ascii=False))
        fp[x["id"]] = hashlib.sha1("\n".join(sorted(parts)).encode()).hexdigest()[:12]
    return fp, tl


def diff(old, new):
    fa, ta = fingerprints(old); fb, tb = fingerprints(new)
    changed = [k for k in fb if fa.get(k) != fb[k]]
    removed = [k for k in fa if k not in fb]
    return changed, removed, ta, tb


def load_notes(p):
    return json.load(open(p)) if p and os.path.exists(p) else []


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): sys.exit(__doc__)
    opt = lambda k, v=None: a[a.index(k) + 1] if k in a else v
    cmd = a[0]
    if cmd == "note":
        spec, notes_p, t, kind, text = json.load(open(a[1])), a[2], float(a[3]), a[4], a[5]
        if kind not in ("good", "fix", "idea"): sys.exit("kind must be good|fix|idea")
        x = shot_at(spec, t); s = x["s"]
        src_t = s["src"] + (t - x["t0"]) * s.get("speed", 1)
        notes = load_notes(notes_p)
        notes.append({"t": t, "shot": x["i"], "id": x["id"], "src_t": round(src_t, 2), "kind": kind, "text": text})
        os.makedirs(os.path.dirname(os.path.abspath(notes_p)), exist_ok=True)
        json.dump(notes, open(notes_p, "w"), ensure_ascii=False, indent=1)
        print(f"note at {t:.2f}s -> shot {x['id']} (source {src_t:.2f}s): {kind} — {text}")
    elif cmd == "sheet":
        spec = json.load(open(a[1])); tl = timeline(spec)
        qa = json.load(open(os.path.join(opt("--qa"), "report.json")))["results"] if opt("--qa") else []
        notes = load_notes(opt("--notes"))
        rows = []
        for x in tl:
            s = x["s"]
            f = [f"{r[0]}: {r[1]}" for r in qa if r[0] in ("FAIL", "WARN") and f"#{x['i']} " in r[1] + " "]
            n = [f"{m['kind']} @{m['t']:.1f}s: {m['text']}" for m in notes if m["shot"] == x["i"]]
            rows.append({"shot": x["id"], "t": [x["t0"], x["t1"]], "src": [s["src"], round(s["src"] + s["dur"] * s.get("speed", 1), 2)],
                         "speed": s.get("speed", 1), "beat": s.get("beat") or s.get("role", ""), "intent": s.get("intent", ""),
                         "design": s.get("design", ""), "qa": f, "notes": n})
        out = opt("--out") or os.path.splitext(a[1])[0] + ".shots.md"
        md = ["| shot | time | source | speed | beat | intent | design | QA | notes |", "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            md.append(f"| {r['shot']} | {r['t'][0]:.1f}–{r['t'][1]:.1f} | {r['src'][0]}–{r['src'][1]} | {r['speed']} | {r['beat']} | {r['intent']} | "
                      f"{r['design']} | {'<br>'.join(r['qa'])} | {'<br>'.join(r['notes'])} |")
        open(out, "w").write("\n".join(md) + "\n")
        json.dump(rows, open(os.path.splitext(out)[0] + ".json", "w"), ensure_ascii=False, indent=1)
        print(f"{len(rows)} shots -> {out}")
    elif cmd == "diff":
        old, new = json.load(open(a[1])), json.load(open(a[2]))
        changed, removed, ta, tb = diff(old, new)
        for k in changed: print(f"changed  {k}")
        for k in removed: print(f"removed  {k}")
        if not changed and not removed: print("no shot changed")
        only = opt("--only")
        bad = []
        if only is not None:
            allow = {x if x.startswith("#") or not x.isdigit() else f"#{x}" for x in only.split(",")}
            bad = [k for k in changed + removed if k not in allow]
            print(("FAIL: outside the redo: " + ", ".join(bad)) if bad else f"OK: only {', '.join(sorted(allow))} changed")
        if opt("--before") and opt("--after") and changed:
            sys.path.insert(0, HERE); import preview
            out = opt("--out") or "shot_diff"; os.makedirs(out, exist_ok=True)
            vids = []
            for tag, src in (("before", opt("--before")), ("after", opt("--after"))):
                if src.endswith(".mp4"): vids.append(src); continue
                p = os.path.join(out, tag + ".mp4"); preview.render(src, p, label=tag); vids.append(p)
            mid = lambda tl, k: next((x["t0"] + x["t1"]) / 2 for x in tl if x["id"] == k)
            for tag, v, tl in (("before", vids[0], ta), ("after", vids[1], tb)):
                ts = [f"{mid(tl, k):.2f}" for k in changed if any(x["id"] == k for x in tl)]
                if ts: subprocess.run([os.path.join(BIN, "frames_sheet"), v, os.path.join(out, f"{tag}.jpg"), "300", *ts], check=True, capture_output=True)
            print(f"before/after of {len(changed)} shot(s) -> {out}/before.jpg, {out}/after.jpg")
        sys.exit(1 if bad else 0)
    else:
        sys.exit(__doc__)


if __name__ == "__main__": main()
