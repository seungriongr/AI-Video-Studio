"""Regression test: rebuild every spec in ../specs/*.json into a scratch folder, run check.py + qa.py, compare with
the golden file (../specs/regression_golden.json). Run after ANY change to build.py / check.py / qa.py / assets.
usage: python3 -I regress.py [--update]      (--update rewrites the golden file after you reviewed the results)
Scratch drafts go to <scratch>/drafts/_regress/<stamp>/ (never installed; safe to delete by hand)."""
import glob, json, os, runpy, subprocess, sys, time, uuid
C = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio_config.py"))["load"]()

HERE = os.path.dirname(os.path.abspath(__file__))
SPECS_DIR = os.environ.get("AVS_REGRESS_SPECS", C["regress"])   # your own regression specs (real footage stays private)
SPECS = sorted(glob.glob(os.path.join(SPECS_DIR, "*.json")))
SPECS = [s for s in SPECS if not s.endswith("regression_golden.json")]
GOLD = os.path.join(SPECS_DIR, "regression_golden.json")
BASE = C["base"]
OUT = os.path.join(C["drafts"], f"_regress/{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}")
os.makedirs(OUT)
gold = json.load(open(GOLD)) if os.path.exists(GOLD) else {}
now, bad = {}, []
for sp in SPECS:
    nm = os.path.basename(sp)[:-5]
    lang = "ja" if nm.startswith("JA") else "en" if nm.startswith("EN") or nm.startswith(("A_", "B_", "C_")) else "zh-TW"
    d = os.path.join(OUT, "R_" + os.path.basename(OUT) + "_" + nm)
    b = subprocess.run([sys.executable, "-I", os.path.join(HERE, "build.py"), BASE, d, sp], capture_output=True, text=True)
    if b.returncode:
        now[nm] = {"build": "FAIL: " + (b.stderr or b.stdout).strip()[-200:]}; continue
    c = subprocess.run([sys.executable, "-I", os.path.join(HERE, "check.py"), d], capture_output=True, text=True)
    q = subprocess.run([sys.executable, "-I", os.path.join(HERE, "qa.py"), d, lang] + ([] if "_clean" in nm else ["--no-loop"]),
                       capture_output=True, text=True)
    qn = os.path.basename(d)
    try:
        rep = json.load(open(os.path.join(C["qa"], qn, "report.json")))
        if q.returncode not in (0, 1) or (q.returncode == 1) != bool(rep["counts"]["FAIL"]):
            raise ValueError("QA exit code disagrees with report")
    except (OSError, ValueError, KeyError) as e:
        now[nm] = {"build": "OK", "qa_error": str(e)}; continue
    j = json.load(open(os.path.join(d, "draft_info.json")))
    now[nm] = {"build": "OK", "check": "OK" if c.returncode == 0 else "FAIL",
               "duration": round(j["duration"] / 1e6, 2), "tracks": [t["type"] for t in j["tracks"]],
               "texts": len(j["materials"]["texts"]), "qa": rep["counts"],
               "qa_fail": [r[1] for r in rep["results"] if r[0] == "FAIL"]}
for nm, r in now.items():
    g = gold.get(nm)
    diffs = []
    if r.get("build") != "OK": diffs.append(r["build"])
    elif r.get("qa_error"): diffs.append("QA execution failed: " + r["qa_error"])
    elif g:
        for k in ("check", "duration", "tracks", "texts"):
            if g.get(k) != r.get(k): diffs.append(f"{k}: {g.get(k)} -> {r.get(k)}")
        if r["qa"]["FAIL"] > g["qa"]["FAIL"]: diffs.append(f"new QA FAILs: {r['qa_fail']}")
    if r.get("qa", {}).get("FAIL"): diffs.append(f"unresolved QA FAIL: {r['qa_fail']}")
    if r.get("check") == "FAIL": diffs.append("check.py FAIL")
    status = "NEW" if not g and not diffs else "REGRESSION" if diffs else "OK"
    if diffs: bad.append(nm)
    q = r.get("qa", {})
    print(f"{status:10} {nm:22} {r.get('duration', '-')}s  check {r.get('check', '-')}  QA F{q.get('FAIL', '-')} W{q.get('WARN', '-')} U{q.get('UNVERIFIED', '-')}"
          + ("  <- " + "; ".join(diffs) if diffs else ""))
missing = sorted(set(gold) - set(now))
if missing: bad.extend(missing); print("missing baseline specs:", missing)
if "--update" in sys.argv:
    if any(r.get("build") != "OK" or r.get("check") != "OK" or r.get("qa_error") or r.get("qa", {}).get("FAIL") for r in now.values()) or missing:
        print("golden NOT updated: execution/validation failed or baseline spec missing"); sys.exit(1)
    if "--approve-baseline" not in sys.argv:
        print("golden NOT updated: inspect reports, then use --update --approve-baseline"); sys.exit(1)
    with open(GOLD + ".tmp", "w") as f: json.dump(now, f, ensure_ascii=False, indent=1)
    os.replace(GOLD + ".tmp", GOLD); print("golden updated")
print(f"{len(now)} specs, {len(bad)} regressions; scratch: {OUT}")
sys.exit(1 if bad and "--update" not in sys.argv else 0)
