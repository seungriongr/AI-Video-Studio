#!/usr/bin/env python3
"""Store Asset Library: every branch's real visuals in one persistent, incremental, rights-aware index.

The library is a folder you keep private (brand photos, partner photos, footage stills never go into this repo):

  <lib>/library.json            the index (a superset of the store_visuals.py index: SV.pick / area_guide read it as is)
  <lib>/files/<area>/<branch>/<type>/<sha1-12>.<ext>   originals, byte-identical copies, named by content
  <lib>/overview.html           all branches at a glance (local file, thumbnails)
  <lib>/missing.md              what each branch still lacks (exterior / sign / entrance / interior / service / publishable)

  asset_library.py add <lib> <file|dir>... --branch ID --origin O --rights R [--source-url U] [--page-url P] [--note N]
        copy originals in (exact duplicates by sha1 are skipped, near duplicates by perceptual hash are linked), then scan
  asset_library.py manifest <lib> <manifest.json> --origin O --rights R
        add every row of a fetch manifest ([{branch_id, file, source_url, page_url, fetched_at, ...}]); unmatched rows skipped
  asset_library.py footage <lib> <video> --branch ID --names "SIGN A,간판" [--rights owned] [--top 3]
        best storefront keyframes from owned footage (store_visuals.scan: OCR sign match x sharpness x steadiness),
        kept with their source time + clip window so an edit can cut to the moving footage, not only the still
  common options: --db branches.json (branch names) --names-file sign_names.json (extra sign texts per branch)
  asset_library.py import <lib> <store_visuals index.json>      bring in an existing index (keeps footage time windows)
  asset_library.py scan <lib> [--force]     analyse new/changed files: size, sharpness, dHash, OCR, Vision labels, faces
  asset_library.py report <lib> --db branches.json [--areas areas.json]    -> overview.html + missing.md
  asset_library.py pick <lib> <branch> [--type exterior|sign|entrance|interior|service] [--publishable]

Rights (same vocabulary as store_visuals.py): owned · partner-licensed (publishable) · brand-site (the brand's own
site: confirm before publishing) · reference-only (map platforms, road view, social posts: checking only, never in a
video). Every record keeps origin, source URL, fetch time, size and the analysis, so any later use can be justified.

Types are evidence, not guesses: "sign" needs the branch's name read by OCR on the image; exterior / entrance / interior
/ service come from Vision scene labels (storefront, door, indoor, luggage...) and are marked with their confidence.
The library never decides how an image is used — full-bleed photo, map fusion, magazine layout or a card is the
director's choice per video; it only says what each image truthfully shows and whether it may be published.
"""
import hashlib, html, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import store_visuals as SV  # noqa: E402

IMG = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tif", ".tiff", ".gif", ".avif"}
RIGHTS = {"owned", "partner-licensed", "brand-site", "reference-only"}
TYPES = ("exterior", "sign", "entrance", "interior", "service")
LAB = {"exterior": {"storefront", "building", "outdoor", "facade", "street", "structure", "shop", "commercial_building", "sidewalk"},
       "entrance": {"door", "portal", "entrance", "gate", "doorway"},
       "interior": {"indoor", "room", "interior_room", "office", "store", "shelf", "counter", "furniture", "retail"},
       "service": {"luggage", "suitcase", "bag", "backpack", "baggage", "locker", "cart"}}


def now(): return time.strftime("%Y-%m-%dT%H:%M:%S")


def load(lib):
    p = os.path.join(lib, "library.json")
    return json.load(open(p)) if os.path.exists(p) else {"version": 1, "assets": []}


def save(lib, idx):
    p = os.path.join(lib, "library.json"); tmp = p + ".tmp"
    json.dump(idx, open(tmp, "w"), ensure_ascii=False, indent=1); os.replace(tmp, p)


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def ham(a, b): return bin(int(a, 16) ^ int(b, 16)).count("1")


def files_in(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, fs in os.walk(p):
                for f in sorted(fs):
                    if os.path.splitext(f)[1].lower() in IMG: yield os.path.join(root, f)
        elif os.path.splitext(p)[1].lower() in IMG: yield p


def add(lib, paths, branch, origin, rights, source_url="", page_url="", note="", area="", fetched_at=""):
    if rights not in RIGHTS: sys.exit(f"unknown rights '{rights}' ({', '.join(sorted(RIGHTS))})")
    idx = load(lib); known = {a.get("sha1") for a in idx["assets"]}; n = 0
    for src in files_in(paths):
        h = sha1(src)
        if h in known: continue
        ext = os.path.splitext(src)[1].lower()
        dst = os.path.join(lib, "files", area or "_area", branch, "_new", h[:12] + ext)
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
        idx["assets"].append({"branch": branch, "file": dst, "kind": "photo", "origin": origin, "rights": rights, "sha1": h,
                              "source_file": os.path.abspath(src), "source_url": source_url, "page_url": page_url,
                              "fetched_at": fetched_at or now(), "added_at": now(), "note": note, "uses": [], "score": 0})
        known.add(h); n += 1
    save(lib, idx); return n


def scan(lib, force=False, db=None, names=None):
    """analyse every new image; classify; move into its type folder; link near-duplicates"""
    idx = load(lib); todo = [a for a in idx["assets"] if os.path.exists(a["file"]) and (force or "scan" not in a)]
    for i in range(0, len(todo), 12):
        part = todo[i:i + 12]
        res = json.loads(subprocess.run([os.path.join(HERE, "bin", "image_scan")] + [a["file"] for a in part],
                                        capture_output=True, text=True, check=True).stdout)
        for a, r in zip(part, res): a["scan"] = {k: r.get(k) for k in ("width", "height", "sharp", "luma", "dhash", "ocr", "labels", "faces", "error")}
    nm = names or {}
    for a in idx["assets"]:
        s = a.get("scan") or {}
        if s.get("error"): a["types"] = []; continue
        labs = {l["id"]: l["conf"] for l in s.get("labels") or []}
        ty = {}
        for t, keys in LAB.items():
            c = max([labs.get(k, 0) for k in keys] or [0])
            if c >= 0.3: ty[t] = round(c, 2)
        hit = [(o["text"], o["h"]) for o in s.get("ocr") or [] if SV.match(o["text"], nm.get(a["branch"], [])) > 0]
        if hit: ty["sign"] = round(max(h for _, h in hit) * 10, 2)
        a["sign_text"] = [t for t, _ in hit][:3]
        a["types"] = sorted(ty, key=lambda t: -ty[t]); a["type_conf"] = ty
        px = (s.get("width") or 0) * (s.get("height") or 0)
        a["quality"] = round(min(1.0, px / 4.0e6) * 0.5 + min(1.0, (s.get("sharp") or 0) / 800) * 0.5, 3)
        a["privacy"] = "faces" if (s.get("faces") or 0) else "ok"
        a.setdefault("uses", [])
        if a["rights"] in SV.PUBLISHABLE and not a["uses"]:
            a["uses"] = ["photo_card", "full_bleed", "end_card"] + (["arrival_cut"] if a.get("source") else [])
        if a.get("kind") == "photo": a["score"] = round(a["quality"] * (1.3 if "sign" in ty else 1.0), 3)
    # near duplicates within a branch: keep the bigger file as the master
    by = {}
    for a in idx["assets"]:
        d = (a.get("scan") or {}).get("dhash")
        if not d: continue
        for m in by.get(a["branch"], []):
            if ham(d, m["scan"]["dhash"]) <= 5:
                big, small = (a, m) if (a["scan"]["width"] or 0) * (a["scan"]["height"] or 0) > (m["scan"]["width"] or 0) * (m["scan"]["height"] or 0) else (m, a)
                small["dup_of"] = big["sha1"]; big.pop("dup_of", None); break
        by.setdefault(a["branch"], []).append(a)
    # file layout follows the main type (renames only inside the library; originals elsewhere untouched)
    for a in idx["assets"]:
        if "/_new/" not in a["file"] and not force: continue
        t = (a.get("types") or ["unclassified"])[0]
        parts = a["file"].split(os.sep); dst = os.sep.join(parts[:-2] + [t, parts[-1]])
        if dst != a["file"] and os.path.exists(a["file"]):
            os.makedirs(os.path.dirname(dst), exist_ok=True); os.replace(a["file"], dst); a["file"] = dst
    save(lib, idx); return len(todo)


def branch_names(db):
    out = {}
    for b in db_rows(db):
        out[b["id"]] = [x for x in [b.get("name_en"), b.get("partner_ko"), b.get("partner")] + b.get("sign_names", []) if x]
    return out


def db_rows(db):
    d = json.load(open(os.path.expanduser(db)))
    rows = d if isinstance(d, list) else d.get("branches", d)
    return rows if isinstance(rows, list) else list(rows.values())


def area_map(spec):
    """--areas: a JSON map {area: [branch ids]} or comma-separated area.json files (slug -> their branch ids, excluded
    branches included), so every branch an area video uses is linked to its library entries"""
    out = {}
    for p in [x for x in (spec or "").split(",") if x.strip()]:
        d = json.load(open(os.path.expanduser(p.strip())))
        if "slug" in d and "branches" in d:
            out.setdefault(d["slug"], []).extend([b["id"] for b in d["branches"]] + list(d.get("excluded") or {}))
        else:
            for k, v in d.items(): out.setdefault(k, []).extend(v)
    return out


def area_of(b, areas):
    for k, ids in (areas or {}).items():
        if b["id"] in ids: return k
    import re
    m = re.search(r"([A-Z][a-z]+)-gu", b.get("addr", ""))
    return m.group(1).lower() if m else "_area"


def pick(lib, branch, type_=None, publishable=True):
    c = [a for a in load(lib)["assets"] if a["branch"] == branch and not a.get("dup_of") and os.path.exists(a["file"])
         and (not publishable or a["rights"] in SV.PUBLISHABLE) and (not type_ or type_ in a.get("types", []))]
    return sorted(c, key=lambda a: -(a.get("quality", 0) + (a.get("type_conf", {}).get(type_, 0) if type_ else 0)))


def report(lib, db, areas=None):
    idx = load(lib); rows = db_rows(db); arm = area_map(areas)
    H = ["<!doctype html><meta charset=utf-8><title>Store Asset Library</title><style>body{font:14px -apple-system;margin:24px;background:#f6f6f4}"
         "h2{margin:28px 0 6px}h3{margin:14px 0 4px}.g{display:flex;flex-wrap:wrap;gap:8px}.c{width:180px;background:#fff;border-radius:8px;"
         "overflow:hidden;font-size:11px;box-shadow:0 1px 3px #0002}.c img{width:180px;height:240px;object-fit:cover;display:block}.c div{padding:5px}"
         ".pub{color:#1F8F4E;font-weight:600}.ref{color:#B54}.dup{opacity:.45}.miss{color:#B54}</style>",
         f"<h1>Store Asset Library</h1><p>{len(idx['assets'])} files · generated {now()}</p>"]
    M = [f"# Store asset gaps ({now()[:10]})", "", "| branch | area | files | publishable | exterior | sign | entrance | interior | service | to confirm (brand-site, max px) | missing (publishable) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    by_area = {}
    for b in rows: by_area.setdefault(area_of(b, arm), []).append(b)
    for ar in sorted(by_area):
        H.append(f"<h2>{html.escape(ar)}</h2>")
        for b in by_area[ar]:
            al = [a for a in idx["assets"] if a["branch"] == b["id"]]
            pub = [a for a in al if a["rights"] in SV.PUBLISHABLE and not a.get("dup_of")]
            cnt = {t: sum(1 for a in pub if t in a.get("types", [])) for t in TYPES}
            miss = [t for t in TYPES if not cnt[t]] + ([] if pub else ["any publishable image"])
            site = [a for a in al if a["rights"] == "brand-site" and not a.get("dup_of")]
            mx = max([((a.get("scan") or {}).get("width") or 0, (a.get("scan") or {}).get("height") or 0) for a in site] or [(0, 0)], key=lambda wh: wh[0] * wh[1])
            conf = f"{len(site)} ({mx[0]}×{mx[1]}{', too small for full frame' if min(mx) < 1080 else ''})" if site else "0"
            M.append(f"| {b['id']} | {ar} | {len(al)} | {len(pub)} | " + " | ".join(str(cnt[t]) for t in TYPES) + f" | {conf} | {', '.join(miss) or '—'} |")
            H.append(f"<h3>{html.escape(b['id'])} · {html.escape(b.get('name_en', ''))} <small class=miss>{html.escape(', '.join(miss))}</small></h3><div class=g>")
            for a in sorted(al, key=lambda a: (a["rights"] not in SV.PUBLISHABLE, -a.get("quality", 0))):
                s = a.get("scan") or {}; cls = "pub" if a["rights"] in SV.PUBLISHABLE else "ref"
                H.append(f"<div class='c{' dup' if a.get('dup_of') else ''}'><img loading=lazy src='file://{html.escape(a['file'])}'>"
                         f"<div><span class={cls}>{html.escape(a['rights'])}</span> · {html.escape(a.get('origin', a.get('kind', '')))}<br>"
                         f"{s.get('width')}×{s.get('height')} · q {a.get('quality', 0)} · {html.escape(', '.join(a.get('types', [])) or '—')}"
                         f"{'<br>faces' if a.get('privacy') == 'faces' else ''}{'<br>dup' if a.get('dup_of') else ''}</div></div>")
            H.append("</div>")
    open(os.path.join(lib, "overview.html"), "w").write("\n".join(H))
    open(os.path.join(lib, "missing.md"), "w").write("\n".join(M) + "\n")
    return os.path.join(lib, "overview.html"), os.path.join(lib, "missing.md")


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if len(a) < 2: sys.exit(__doc__)
    cmd, lib = a[0], os.path.expanduser(a[1]); os.makedirs(lib, exist_ok=True)
    db = opt("--db"); names = branch_names(db) if db else {}
    if opt("--names-file"):                  # private {branch: ["SIGN TEXT", "간판"]} — partner signs often differ from branch names
        for k, v in json.load(open(os.path.expanduser(opt("--names-file")))).items(): names[k] = names.get(k, []) + v
    if cmd == "add":
        pos = [x for i, x in enumerate(a[2:], 2) if not x.startswith("--") and not a[i - 1].startswith("--")]
        print(add(lib, pos, opt("--branch"), opt("--origin", "owned"), opt("--rights", "owned"), opt("--source-url", ""), opt("--page-url", ""),
                  opt("--note", ""), opt("--area", "")), "added"); print(scan(lib, names=names), "scanned")
    elif cmd == "manifest":
        rows = json.load(open(a[2])); rows = rows if isinstance(rows, list) else rows.get("files", rows.get("rows", []))
        k = 0; base = os.path.dirname(os.path.abspath(a[2]))
        for r in rows:
            r["file"] = r["file"] if os.path.isabs(r["file"]) else os.path.join(base, r["file"])   # paths relative to the manifest
            if not r.get("branch_id") or r["branch_id"].startswith("_") or not os.path.exists(r["file"]): continue
            k += add(lib, [r["file"]], r["branch_id"], opt("--origin", "brand-site"), opt("--rights", "brand-site"), r.get("source_url", ""),
                     r.get("page_url", ""), r.get("notes", "") or r.get("alt_text", ""), opt("--area", ""), r.get("fetched_at", ""))
        print(k, "added"); print(scan(lib, names=names), "scanned")
    elif cmd == "footage":
        picked, files = SV.scan(a[2], opt("--branch"), os.path.join(lib, "library.json"), [n.strip() for n in opt("--names", "").split(",") if n.strip()],
                                opt("--rights", "owned"), os.path.join(lib, "files", "_footage", opt("--branch")), int(opt("--top", 3)))
        idx = load(lib)
        for x in idx["assets"]:
            if x["file"] in files: x.update(origin="footage-keyframe", sha1=sha1(x["file"]), added_at=now())
        save(lib, idx); print(len(files), "keyframes"); print(scan(lib, names=names), "scanned")
    elif cmd == "import":      # an existing store_visuals index (keeps source video, src_t and clip window)
        idx = load(lib); known = {x.get("sha1") for x in idx["assets"]}; k = 0
        for x in json.load(open(a[2]))["assets"]:
            if not os.path.exists(x["file"]): continue
            h = sha1(x["file"])
            if h in known: continue
            dst = os.path.join(lib, "files", "_footage", x["branch"], h[:12] + os.path.splitext(x["file"])[1].lower())
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(x["file"], dst)
            idx["assets"].append({**x, "file": dst, "sha1": h, "source_file": x["file"], "added_at": now(),
                                  "origin": "footage-keyframe" if x.get("source") else x.get("origin", "imported")}); known.add(h); k += 1
        save(lib, idx); print(k, "imported"); print(scan(lib, names=names), "scanned")
    elif cmd == "scan": print(scan(lib, "--force" in a, names=names), "scanned")
    elif cmd == "report": print(*report(lib, db, opt("--areas")), sep="\n")
    elif cmd == "pick":
        for x in pick(lib, a[2], opt("--type"), "--publishable" in a or "--all" not in a)[:5]:
            print(f"{x.get('quality', 0):.2f} {x['rights']:16} {','.join(x.get('types', [])):28} {x['file']}")
    else: sys.exit(__doc__)
