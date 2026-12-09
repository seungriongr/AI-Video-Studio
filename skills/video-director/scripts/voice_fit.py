#!/usr/bin/env python3
"""Fit a REAL voice-over (Vrew export, any wav/mp3/m4a/mp4) to a spec: measure, align, place, retime subtitles.

usage: python3 -I voice_fit.py <spec.json> <rows.json> <voice_audio> <out_spec.json> [--srt vrew.srt] [--lang zh-TW|ja|en]
                               [--keep-ambience] [--no-add-subtitles]
  rows.json  = the timed script from voice_script.py (<prefix>.json: [{start,end,text}]) - the PLAN.
  voice      = the real audio. An mp4/mov is fine: its audio track is used as is.
  --srt      = Vrew's own subtitle export for the same project (exact clip times; preferred when available).

What it does (read-only on every input; writes only <out_spec>.json and <out_spec>.fit.md):
 1. measures the audio with bin/audio_probe (duration, peak, loudness, spoken phrases);
 2. groups phrases into one block per script row (dynamic programming: text length vs phrase length, cuts at pauses),
    or takes the cue times from --srt;
 3. places each block on the timeline at its planned shot (never before the previous block; may start up to 0.6 s
    early only if the end would overflow); blocks keep their real length - the voice is never sped up or stretched;
 4. retimes the spec's subtitles to the real voice (subtitle text = script row text, matched after removing
    spaces/punctuation; rows split by voice_script are joined back), adds missing ones in the style of the others;
 5. audio mix: shots muted; with --keep-ambience a shot keeps its own volume, capped at 0.15 where the voice plays
    over it and at 0.5 elsewhere (rain, steps, a real thud carry mood); music <=0.25 under voice, voice 1.0.
Exit 1 with a clear reason when the voice cannot fit (too long for the video, a line starts after its shot is gone,
phrase count mismatch). Fix by shortening that line in the narration and regenerating it in Vrew - never by speeding up.
"""
import copy, json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAP, EARLY, LAG_WARN, HOLD = 0.08, 0.6, 1.0, 0.3
READ = {"zh-TW": 6.0, "ja": 8.0, "en": 15.0}

def norm(t): return re.sub(r"[\s　，。！？、；：,.!?;:'\"「」『』（）()…\-–—~]+", "", t).lower()

def units(t, lang):
    w = len(re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", t))
    c = len(re.findall(r"[぀-ヿ㐀-鿿豈-﫿가-힯]", t))
    return max(1, w + c if lang == "en" else 2 * w + c)

def read_len(t, lang):
    return (len(t) if lang == "en" else len(re.sub(r"[A-Za-z0-9]+", "xx", re.sub(r"\s+", "", t)))) / READ[lang]

def probe(path, *extra):
    r = subprocess.run([os.path.join(HERE, "bin", "audio_probe"), path, *extra], capture_output=True, text=True)
    if r.returncode: sys.exit(f"FAIL: audio_probe: {r.stdout.strip() or r.stderr.strip()[-300:]}")
    j = json.loads(r.stdout)
    if "error" in j: sys.exit(f"FAIL: {path}: {j['error']}")
    return j

def group(segs, texts, lang):
    """split M phrases into N contiguous blocks; cost = length mismatch vs text share, bonus for cutting at long pauses"""
    M, N = len(segs), len(texts)
    u = [units(t, lang) for t in texts]
    gaps = [segs[k + 1][0] - segs[k][1] for k in range(M - 1)]
    mg = sorted(gaps, reverse=True)[N - 2] if N > 1 and gaps else 0.0     # typical between-clip pause
    span = segs[-1][1] - segs[0][0] - (N - 1) * mg
    E = [max(0.3, span * x / sum(u)) for x in u]
    INF = float("inf"); cost = [[INF] * (M + 1) for _ in range(N + 1)]; back = [[0] * (M + 1) for _ in range(N + 1)]
    cost[0][0] = 0
    for i in range(1, N + 1):
        for k in range(i, M - (N - i) + 1):          # block i ends with phrase k-1
            for j in range(i - 1, k):                 # block i starts with phrase j
                if cost[i - 1][j] == INF: continue
                d = segs[k - 1][1] - segs[j][0]
                c = cost[i - 1][j] + math.log(d / E[i - 1]) ** 2 - (2.0 * min(gaps[j - 1], 1.0) if j > 0 else 0)
                if c < cost[i][k]: cost[i][k], back[i][k] = c, j
    out, k = [], M
    for i in range(N, 0, -1):
        j = back[i][k]; out.append((segs[j][0], segs[k - 1][1])); k = j
    return out[::-1]

def parse_srt(p):
    cues = []
    for b in re.split(r"\n\s*\n", open(p, encoding="utf-8-sig").read().strip()):
        ls = [l for l in b.strip().splitlines() if l.strip()]
        tl = next((l for l in ls if "-->" in l), None)
        if not tl: continue
        f = lambda s: (lambda h, m, x: int(h) * 3600 + int(m) * 60 + float(x.replace(",", ".")))(*s.strip().split(":"))
        a, b2 = tl.split("-->"); cues.append((f(a), f(b2), " ".join(ls[ls.index(tl) + 1:])))
    return cues

def match_texts(spec_texts, rows):
    """{text index: (first row, last row)} for spec texts whose words equal rows i..j joined.
    Subtitles (layer 0) are matched first, so a label with the same words never takes a voice row.
    Texts with "layout": "fixed" are designed titles: never used as subtitles, even when the voice says the same words."""
    rowmap, used, N = {}, set(), len(rows)
    for ti in sorted(range(len(spec_texts)), key=lambda ti: spec_texts[ti].get("layer", 1) != 0):
        if spec_texts[ti].get("layout") == "fixed": continue
        k = norm(spec_texts[ti].get("text", ""))
        if not k: continue
        for i in range(N):
            acc = ""
            for j in range(i, N):
                acc += norm(rows[j])
                if acc == k and not any(r in used for r in range(i, j + 1)):
                    rowmap[ti] = (i, j); used.update(range(i, j + 1)); break
                if not k.startswith(acc): break
            if ti in rowmap: break
    return rowmap

VOICE_TARGET_RMS, VOICE_CEILING, VOICE_MAX_VOL = -16.0, -1.5, 1.0


def auto_gain(peak_db, rms_db, target=VOICE_TARGET_RMS, ceiling=VOICE_CEILING, max_vol=VOICE_MAX_VOL):
    """voice track volume from the measured take (owner decision 2026-12-08: no fixed 0.8 floor): bring the voiced
    RMS toward `target` but never let the mixed sample peak exceed `ceiling`; no boost above max_vol (CapCut's >1
    gain is unverified). Returns (volume, mixed_peak_db, mixed_rms_db)."""
    g = min(ceiling - peak_db, target - rms_db)
    vol = min(max_vol, 10 ** (g / 20))
    gdb = 20 * math.log10(vol)
    return round(vol, 3), round(peak_db + gdb, 2), round(rms_db + gdb, 2)


def main():
    a = sys.argv[1:]
    if len(a) < 4: sys.exit(__doc__)
    spec_p, rows_p, voice, out_p = (os.path.abspath(x) for x in a[:4])
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    spec = json.load(open(spec_p)); rows = json.load(open(rows_p))
    if os.path.exists(out_p): sys.exit(f"FAIL: {out_p} exists (write a new name)")
    lang = opt("--lang") or spec.get("lang") or ("ja" if "/JA" in spec_p or os.path.basename(spec_p).startswith("JA") else
                                                  "en" if os.path.basename(spec_p).startswith("EN") else "zh-TW")
    texts = [r["text"] for r in rows]; N = len(rows)
    if os.path.splitext(voice)[1].lower() in (".mp4", ".mov", ".m4v"):     # Vrew video export -> audio-only m4a for CapCut
        m4a = out_p[:-5] + ".voice.m4a"
        if not os.path.exists(m4a):
            e = probe(voice, "--export", m4a)
            if e.get("export") != m4a: sys.exit(f"FAIL: could not extract audio from {voice}: {e.get('export') or e.get('export_error')}")
        voice = m4a
    pr = probe(voice)
    log, warn, fail = [], [], []
    # ---- 1-2 measure + align ----
    if opt("--srt"):
        cues = parse_srt(opt("--srt"))
        if len(cues) != N: sys.exit(f"FAIL: Vrew SRT has {len(cues)} cues, script has {N} rows - export the same project")
        blocks = []
        for (c0, c1, ct), t in zip(cues, texts):
            if norm(ct) != norm(t): warn.append(f"Vrew subtitle differs from script: '{ct}' vs '{t}' (check no fact changed)")
            inside = [s for s in pr["segments"] if s[1] > c0 and s[0] < c1]
            blocks.append((max(c0, inside[0][0]) if inside else c0, min(c1, inside[-1][1]) if inside else c1))
        src = "vrew-srt"
    else:
        segs = pr["segments"]
        if len(segs) < N: segs = probe(voice, "--min-gap", "0.08", "--thr", "-45")["segments"]
        if len(segs) < N:
            sys.exit(f"FAIL: the voice has {len(segs)} phrases but the script has {N} lines (lines run together?) - "
                     f"export Vrew's SRT too and pass --srt, or add a pause between clips")
        blocks = group(segs, texts, lang); src = f"audio ({len(segs)} phrases -> {N} lines)"
    for (b0, b1), t in zip(blocks, texts):
        exp = units(t, lang) / {"zh-TW": 6.5, "ja": 8.5, "en": 3.0}[lang]
        if not 0.4 <= (b1 - b0) / exp <= 2.5: warn.append(f"'{t}': voice {b1 - b0:.2f}s vs expected {exp:.2f}s - alignment may be off, listen")
    # ---- 3 place ----
    total = sum(s["dur"] for s in spec["shots"])
    v = [b1 - b0 for b0, b1 in blocks]; P = [r["start"] for r in rows]; W = [r["end"] for r in rows]
    at, prev = [], -GAP
    for i in range(N):
        x = max(P[i], prev + GAP); at.append(x); prev = x + v[i]
    over_by = prev - (total - 0.05)                            # >0: forward placement runs past the end
    if prev > total - 0.05:                                    # overflow -> pull lines earlier (<= EARLY s before plan)
        latest = total - 0.05
        for i in range(N - 1, -1, -1):
            at[i] = min(at[i], latest - v[i]); latest = at[i] - GAP
    prev = -GAP
    for i in range(N):
        if at[i] < max(0.0, P[i] - EARLY) - 1e-6 or at[i] < prev + GAP - 1e-6:
            fail.append(f"the voice runs {over_by:.2f}s past the {total:.1f}s video even when lines start up to {EARLY}s early "
                        f"(blocked at line {i + 1} '{texts[i]}') - shorten lines {i + 1}-{N} (or earlier ones) and regenerate them in Vrew")
            break
        if at[i] > W[i] - 0.3: fail.append(f"line {i + 1} '{texts[i]}': voice starts at {at[i]:.2f}s, its shot ends at {W[i] + 0.1:.2f}s - shorten earlier lines")
        elif at[i] - P[i] > LAG_WARN: warn.append(f"line {i + 1} '{texts[i]}': voice lags its shot by {at[i] - P[i]:.2f}s")
        prev = at[i] + v[i]
    # ---- 4 subtitles ----
    out = copy.deepcopy(spec)
    rowmap = match_texts(out["texts"], texts); used = {r for i, j in rowmap.values() for r in range(i, j + 1)}
    # one subtitle per voice clip (the user's Vrew layout): a subtitle that covers several clips is split per clip
    for ti, (i, j) in list(rowmap.items()):
        if j > i:
            out["texts"][ti]["text"] = texts[i]; rowmap[ti] = (i, i)
            for k in range(i + 1, j + 1):
                nt = copy.deepcopy(out["texts"][ti]); nt["text"] = texts[k]
                out["texts"].append(nt); rowmap[len(out["texts"]) - 1] = (k, k)
            log.append(f"subtitle split per voice clip: {' | '.join(texts[i:j + 1])}")
    style = next((out["texts"][ti] for ti in rowmap), {"y": 0.5, "scale": 0.56, "layer": 0})
    if "--no-add-subtitles" not in a:
        for i in range(N):
            if i not in used:
                nt = {k: v2 for k, v2 in style.items() if k not in ("text", "shot", "shots", "at", "dur")}
                nt["text"] = texts[i]; out["texts"].append(nt); rowmap[len(out["texts"]) - 1] = (i, i); used.add(i)
                log.append(f"added subtitle for '{texts[i]}' (style of the other subtitles)")
    elif len(used) < N: warn.append(f"{N - len(used)} script lines have no subtitle")
    starts = sorted((at[i], ti) for ti, (i, j) in rowmap.items())
    for n, (s0, ti) in enumerate(starts):
        i, j = rowmap[ti]; tx = out["texts"][ti]
        nxt = starts[n + 1][0] - 0.05 if n + 1 < len(starts) else total
        end = min(nxt, max(at[j] + v[j] + HOLD, s0 + read_len(tx["text"], lang)), total)
        if end - s0 < read_len(tx["text"], lang) - 0.05: warn.append(f"subtitle '{tx['text']}' visible {end - s0:.2f}s < reading time {read_len(tx['text'], lang):.2f}s")
        for k in ("shot", "shots"): tx.pop(k, None)
        tx["at"], tx["dur"] = round(max(0.0, s0 - 0.05), 3), round(end - max(0.0, s0 - 0.05), 3)
    # ---- 5 mix ----
    t0 = 0.0
    for s in out["shots"]:
        t1 = t0 + s["dur"]
        under = any(at[i] < t1 and at[i] + v[i] > t0 for i in range(N))      # the voice plays over this shot
        s["volume"] = min(s.get("volume", 0.0), 0.15 if under else 0.5) if "--keep-ambience" in a else 0.0
        t0 = t1
    if out.get("music"):
        if out["music"].get("volume", 0.6) > 0.25: log.append(f"music {out['music'].get('volume', 0.6)} -> 0.25 under voice")
        out["music"]["volume"] = min(out["music"].get("volume", 0.6), 0.25)
    vo = voice
    vol, mpk, mrms = auto_gain(pr["peak_db"], pr["voiced_rms_db"])
    out["voice"] = {"path": vo, "durationUs": round(pr["duration"] * 1e6), "volume": vol,
                    "segments": [{"at": round(at[i], 3), "src": round(blocks[i][0], 3), "dur": round(v[i], 3), "text": texts[i]} for i in range(N)],
                    "fit": {"source": src, "peak_db": pr["peak_db"], "voiced_rms_db": pr["voiced_rms_db"], "lang": lang,
                            "plan": [{"start": P[i], "end": W[i]} for i in range(N)],
                            "gain": {"volume": vol, "mixed_peak_db": mpk, "mixed_rms_db": mrms, "rule": "auto_gain: RMS -> -16, peak <= -1.5"}}}
    if mpk > -1.0: warn.append(f"voice peak after gain {mpk} dBFS (clipping risk)")
    if not -24 <= mrms <= -10: warn.append(f"voice loudness after gain {mrms} dBFS outside -24..-10 (too quiet: needs a louder take)")
    md = [f"# Voice fit — {os.path.basename(out_p)}", f"- voice: {vo} ({pr['duration']:.2f}s, peak {pr['peak_db']} dBFS, voiced RMS {pr['voiced_rms_db']} dBFS)",
          f"- alignment: {src} · video {total:.2f}s · lang {lang}", "",
          "| # | line | plan | voice at | drift | len | status |", "|---|---|---|---|---|---|---|"]
    for i in range(N):
        st = "LAG" if at[i] - P[i] > LAG_WARN else "ok"
        md.append(f"| {i + 1} | {texts[i]} | {P[i]:.2f} | {at[i]:.2f} | {at[i] - P[i]:+.2f} | {v[i]:.2f} | {st} |")
    md += ["", "## FAIL"] + [f"- {x}" for x in fail] + ["", "## WARN"] + [f"- {x}" for x in warn] + ["", "## Changes"] + [f"- {x}" for x in log]
    open(out_p[:-5] + ".fit.md", "w").write("\n".join(md) + "\n")
    if fail:
        print("FAIL voice fit:\n" + "\n".join("- " + x for x in fail) + f"\nreport: {out_p[:-5]}.fit.md"); return 1
    json.dump(out, open(out_p, "w"), ensure_ascii=False, indent=1)
    print(f"OK voice fit: {N} lines, {src}, {len(warn)} WARN -> {out_p} (+ .fit.md)")
    for x in warn: print("WARN", x)
    return 0

if __name__ == "__main__": raise SystemExit(main())
