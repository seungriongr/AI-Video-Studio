#!/usr/bin/env python3
"""Re-cut a TTS tool's SRT so it has exactly one cue per script row (what `voice_fit.py --srt` needs).

TTS tools such as Vrew write one cue per *clip they made*, not per script row: lines read without a pause are joined
into one cue, long lines are split at punctuation. This maps the script rows onto the SRT text (spaces and punctuation
ignored) and places each row boundary that falls inside a cue at the nearest real pause in the audio
(`bin/audio_probe` phrases), falling back to the character position. The words must match exactly; otherwise it stops
and shows where they differ (the TTS tool must not reword facts).

usage: python3 -I srt_split.py <tool.srt> <rows.json> <voice_audio> <out.srt>
  rows.json = the timed script from voice_script.py ([{start,end,text}]).
Writes only <out.srt>; refuses to overwrite.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = 0.8                                     # a pause must lie within this many seconds of the character estimate

def norm(t): return re.sub(r"[\s　，。！？、；：,.!?;:'\"「」『』（）()…\-–—~]+", "", t).lower()

def parse_srt(text):
    cues = []
    for b in re.split(r"\n\s*\n", text.replace("\r", "").lstrip("﻿").strip()):
        ls = [l for l in b.strip().splitlines() if l.strip()]
        tl = next((l for l in ls if "-->" in l), None)
        if not tl: continue
        f = lambda s: (lambda h, m, x: int(h) * 3600 + int(m) * 60 + float(x.replace(",", ".")))(*s.strip().split(":"))
        a, b2 = tl.split("-->"); cues.append((f(a), f(b2), " ".join(ls[ls.index(tl) + 1:])))
    return cues

def split(cues, rows, segments):
    """cues: [(start, end, text)], rows: [text], segments: [[start, end]] spoken phrases of the audio.
    Returns ([(start, end, row_text)], log). Raises ValueError when the words differ."""
    chars = []                                  # (cue index, position of the char inside its cue 0..1)
    for ci, (_, _, t) in enumerate(cues):
        n = norm(t); chars += [(ci, (k + 0.5) / len(n)) for k in range(len(n))]
    S, R = "".join(norm(c[2]) for c in cues), "".join(norm(r) for r in rows)
    if S != R:
        k = next((i for i in range(min(len(S), len(R))) if S[i] != R[i]), min(len(S), len(R)))
        raise ValueError(f"SRT text differs from the script at char {k}: SRT '…{S[max(0, k - 8):k + 12]}' "
                         f"vs script '…{R[max(0, k - 8):k + 12]}'")
    gaps = [(a[1] + b[0]) / 2 for a, b in zip(segments, segments[1:])]
    ests, pos = [], 0                          # character-position estimate of every row boundary
    for r in rows[:-1]:
        pos += len(norm(r)); ca, _ = chars[pos - 1]; cb, fb = chars[pos]
        if ca != cb: ests.append((None, ca, cb)); continue
        c0, c1, ct = cues[ca]; ests.append((c0 + (c1 - c0) * (fb - 0.5 / len(norm(ct))), ca, cb))
    bounds, log = [], []
    for i, (r, (est, ca, cb)) in enumerate(zip(rows, ests)):
        if est is None: bounds.append((cues[ca][1], cues[cb][0])); continue
        c0, c1, ct = cues[ca]
        lo = max(c0, bounds[-1][1] if bounds else c0)                   # after the previous boundary: no pause used twice
        nxt = ests[i + 1][0] if i + 1 < len(ests) and ests[i + 1][1] == ca else None
        hi = c1 if nxt is None else nxt                                   # before the next row's estimate: rows keep their order
        near = [g for g in gaps if lo < g < hi and abs(g - est) < SNAP]
        t = min(near, key=lambda g: abs(g - est)) if near else min(max(est, lo), hi)
        log.append(f"split '{ct}' after '{r}' at {t:.2f}s ({'pause' if near else 'character estimate'}, est {est:.2f}s)")
        bounds.append((t, t))
    starts = [cues[0][0]] + [b[1] for b in bounds]; ends = [b[0] for b in bounds] + [cues[-1][1]]
    return list(zip(starts, ends, rows)), log

def ts(x):
    ms = round(x * 1000); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def main():
    if len(sys.argv) != 5: sys.exit(__doc__)
    srt, rows_p, audio, out = sys.argv[1:]
    if os.path.exists(out): sys.exit(f"FAIL: {out} exists (write a new name)")
    cues = parse_srt(open(srt, encoding="utf-8").read()); rows = [r["text"] for r in json.load(open(rows_p))]
    r = subprocess.run([os.path.join(HERE, "bin", "audio_probe"), audio, "--min-gap", "0.08", "--thr", "-45"],
                       capture_output=True, text=True)
    if r.returncode: sys.exit(f"FAIL: audio_probe: {r.stdout.strip() or r.stderr.strip()[-300:]}")
    try: cut, log = split(cues, rows, json.loads(r.stdout)["segments"])
    except ValueError as e: sys.exit(f"FAIL: {e}")
    with open(out, "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(cut, 1): f.write(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n\n")
    print(f"OK {len(cues)} tool cues -> {len(rows)} rows -> {out}")
    for x in log: print(" ", x)

if __name__ == "__main__": main()
