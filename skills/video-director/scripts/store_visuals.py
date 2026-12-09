#!/usr/bin/env python3
"""Store Visual Intelligence: find, verify and index real storefront visuals for each branch.

  store_visuals.py scan <video> <branch_id> <index.json> --names "CAFE LOTUS,카페로터스" --rights owned [--lib DIR] [--top 3]
  store_visuals.py list <index.json> [branch_id]
  store_visuals.py pick <index.json> <branch_id> [--use photo_card]      best usable asset (or nothing -> map-only)

How a frame is chosen (real footage only, nothing generated): Vision OCR reads every sampled frame; a frame counts
only if the sign text matches one of the branch's names (fuzzy, OCR confusions like O/0 allowed). Score = sign
height (readable at phone size) x sharpness (percentile within the clip) x steadiness (low motion). Top frames at
least 2 s apart are saved as full-resolution stills and indexed.

Rights are part of the record, not an afterthought:
  owned            footage shot by the brand (usable in published videos)
  partner-licensed photo the partner gave permission for (record who / when in "note")
  brand-site       image published on the brand's own site — confirm the rights before publishing
  reference-only   map-platform photos / road view / social posts: for checking a storefront, NEVER embedded
Only owned and partner-licensed assets are returned by `pick` for publishing; brand-site needs --allow-unconfirmed.
A branch with no usable asset falls back to the map + information card: the video is still produced.
"""
import difflib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin")
PUBLISHABLE = {"owned", "partner-licensed"}
CONFUSE = str.maketrans({"0": "O", "1": "I", "|": "I", "）": ")", "（": "(", "5": "S", "8": "B"})


def norm(s):
    return re.sub(r"[^0-9A-Z가-힣一-龥ぁ-んァ-ン]", "", str(s).upper().translate(CONFUSE))


def match(text, names, cut=0.72):
    """True if OCR text contains (or nearly contains) one of the names; partial signs need ≥ 5 matching chars."""
    t = norm(text)
    if not t:
        return 0.0
    best = 0.0
    for n in names:
        n2 = norm(n)
        if not n2:
            continue
        if n2 in t:
            return 1.0
        # sliding window over the OCR string, same length as the name
        for i in range(max(1, len(t) - len(n2) + 1)):
            r = difflib.SequenceMatcher(None, t[i:i + len(n2)], n2).ratio()
            best = max(best, r)
        if len(t) >= 5 and t in n2:  # a cropped sign ("MONEYB") still counts, scaled by how much is visible
            best = max(best, 0.6 + 0.4 * len(t) / len(n2))
    return best if best >= cut else 0.0


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=1800, check=True).stdout


def scan(video, branch, index, names, rights="owned", lib=None, top=3, step=0.5, note=""):
    if rights not in PUBLISHABLE | {"brand-site", "reference-only"}:
        raise SystemExit(f"unknown rights '{rights}'")
    ocr = json.loads(_run([os.path.join(BIN, "ref_scan"), video, str(step)]))
    tmp = os.path.join(os.path.dirname(os.path.abspath(index)), f".scan_{branch}")
    _run([os.path.join(BIN, "analyze_video"), video, tmp, str(step), "2"])
    met = {}
    for ln in open(os.path.join(tmp, "metrics.csv")).read().splitlines()[1:]:
        t, sh, mo = map(float, ln.split(","))
        met[round(t, 2)] = (sh, mo)
    shs = sorted(v[0] for v in met.values()) or [1]
    mos = sorted(v[1] for v in met.values()) or [1]
    pct = lambda arr, v: sum(1 for x in arr if x <= v) / len(arr)
    cands = []
    for s in ocr["samples"]:
        hits = [(match(x.get("s", ""), names), x) for x in s["texts"]]
        hits = [(m, x) for m, x in hits if m]
        if not hits:
            continue
        m, x = max(hits, key=lambda h: h[0] * h[1].get("h", 0))
        sh, mo = met.get(round(s["t"], 2), (shs[len(shs) // 2], mos[len(mos) // 2]))
        score = m * min(1.0, x.get("h", 0) / 0.08) * (0.4 + 0.6 * pct(shs, sh)) * (1.2 - pct(mos, mo))
        cands.append({"t": s["t"], "score": round(score, 3), "ocr": x.get("s"), "sign_h": round(x.get("h", 0), 3),
                      "box": x.get("box") or [x.get(k) for k in ("x", "y", "w", "h") if k in x],
                      "sharp_pct": round(pct(shs, sh), 2), "motion_pct": round(pct(mos, mo), 2)})
    picked = []
    for c in sorted(cands, key=lambda c: -c["score"]):
        if all(abs(c["t"] - p["t"]) >= 2 for p in picked):
            picked.append(c)
        if len(picked) >= top:
            break
    lib = lib or os.path.join(os.path.dirname(os.path.abspath(index)), "visuals", branch)
    os.makedirs(lib, exist_ok=True)
    stem = os.path.join(lib, re.sub(r"\W+", "_", os.path.splitext(os.path.basename(video))[0]))
    files = _run([os.path.join(BIN, "frame_grab"), video, stem] + [f"{p['t']:.2f}" for p in picked]).split()
    idx = json.load(open(index)) if os.path.exists(index) else {"assets": []}
    today = time.strftime("%Y-%m-%d")
    for p, f in zip(picked, files):
        idx["assets"] = [a for a in idx["assets"] if a.get("file") != f]
        idx["assets"].append({"branch": branch, "file": f, "kind": "footage-still", "source": video, "src_t": p["t"],
                              "clip": [max(0, p["t"] - 1.5), p["t"] + 1.5], "rights": rights, "note": note,
                              "verified": today, "verify_method": f"OCR sign '{p['ocr']}' matched {names}",
                              "score": p["score"], "sign_h": p["sign_h"], "sharp_pct": p["sharp_pct"],
                              "motion_pct": p["motion_pct"], "uses": ["photo_card", "arrival_cut", "end_card"]})
    json.dump(idx, open(index, "w"), ensure_ascii=False, indent=1)
    return picked, files


def pick(index, branch, use="photo_card", allow_unconfirmed=False):
    idx = json.load(open(index)) if os.path.exists(index) else {"assets": []}
    ok = PUBLISHABLE | ({"brand-site"} if allow_unconfirmed else set())
    # works on a store_visuals index and on an asset_library index (a superset): duplicates and frames with
    # recognisable faces (privacy == "faces") are never picked for publishing
    c = [a for a in idx["assets"] if a["branch"] == branch and a["rights"] in ok and use in a.get("uses", [use])
         and not a.get("dup_of") and a.get("privacy") != "faces" and os.path.exists(a["file"])]
    return max(c, key=lambda a: a.get("score", 0)) if c else None


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if not a:
        sys.exit(__doc__)
    if a[0] == "scan":
        picked, files = scan(a[1], a[2], a[3], [n.strip() for n in opt("--names", "").split(",") if n.strip()],
                             opt("--rights", "owned"), opt("--lib"), int(opt("--top", 3)), note=opt("--note", ""))
        for p, f in zip(picked, files):
            print(f"{p['t']:7.2f}s score {p['score']:.2f} sign '{p['ocr']}' h={p['sign_h']} -> {f}")
        if not picked:
            print("no frame shows a readable sign for", a[2], "-> map-only for this branch")
    elif a[0] == "list":
        for x in json.load(open(a[1]))["assets"]:
            if len(a) < 3 or x["branch"] == a[2]:
                print(f"{x['branch']:14} {x['rights']:15} {x.get('score', 0):.2f} {x['kind']:14} {os.path.basename(x['file'])}")
    elif a[0] == "pick":
        r = pick(a[1], a[2], opt("--use", "photo_card"), "--allow-unconfirmed" in a)
        print(json.dumps(r, ensure_ascii=False, indent=1) if r else "none -> map + info card")
    else:
        sys.exit(__doc__)
