#!/usr/bin/env python3
"""Original sound effects, synthesized from code (no samples, no third-party audio -> no licence question).

  sfx.py make <dir>            -> <dir>/ui_sheet.wav + ui_sheet.json (every sound at a fixed offset in ONE file, so a
                                  CapCut draft needs one audio material and each hit is an editable segment)
  sfx.py list <dir>            -> the sounds in a sheet

The set is small on purpose: functional UI sounds for information motion graphics (a pin lands, a card arrives, the
map cuts into real footage, the end card). They are quiet, short and band-limited so they sit under a voice.
Taste is a choice per video: a project may use none of them, a few, or a licensed library instead (see
references/sound-design.md). Every file this writes carries "licence": "original" in its manifest.
"""
import json, math, os, random, struct, sys, wave

SR = 48000


def env(n, a, d, curve=4.0):
    """attack (samples) + exponential decay over the rest"""
    out = []
    for i in range(n):
        if i < a: out.append(i / max(1, a))
        else: out.append(math.exp(-curve * (i - a) / max(1, n - a)))
    return out


def lowpass(x, cut):
    a = math.exp(-2 * math.pi * cut / SR); y, o = 0.0, []
    for v in x: y = (1 - a) * v + a * y; o.append(y)
    return o


def highpass(x, cut):
    lp = lowpass(x, cut); return [a - b for a, b in zip(x, lp)]


def norm(x, peak_db):
    m = max(1e-9, max(abs(v) for v in x)); g = 10 ** (peak_db / 20) / m
    return [v * g for v in x]


def pop(dur=0.16):
    """a pin lands: short pitched blip gliding down, soft click on top"""
    n = int(dur * SR); e = env(n, int(0.002 * SR), n, 7.0); ph = 0.0; x = []
    for i in range(n):
        f = 1350 * math.exp(-i / (0.035 * SR)) + 520
        ph += 2 * math.pi * f / SR; x.append(math.sin(ph) * e[i])
    return norm(x, -6)


def tick(dur=0.09):
    """a card arrives: wooden tick (two damped partials + a breath of noise)"""
    n = int(dur * SR); rnd = random.Random(7); x = []
    for i in range(n):
        t = i / SR
        x.append(0.6 * math.sin(2 * math.pi * 1900 * t) * math.exp(-t * 70) + 0.35 * math.sin(2 * math.pi * 3150 * t) * math.exp(-t * 95)
                 + 0.15 * (rnd.random() * 2 - 1) * math.exp(-t * 160))
    return norm(lowpass(x, 6000), -8)


def whoosh(dur=0.62):
    """map -> footage: filtered noise swelling INTO the cut (peak at the end, where the cut is), then a quick tail"""
    n = int(dur * SR); rnd = random.Random(11); raw = [rnd.random() * 2 - 1 for _ in range(n)]
    x, y = [], 0.0
    for i in range(n):
        p = i / n; cut = 300 + 4200 * p ** 2               # brighter as it approaches the cut
        a = math.exp(-2 * math.pi * cut / SR); y = (1 - a) * raw[i] + a * y
        g = (p ** 2.2) if p < 0.86 else math.exp(-(p - 0.86) * 30) * 0.86 ** 2.2
        x.append(y * g)
    return norm(highpass(x, 120), -7)


def chime(dur=1.1):
    """end card: two soft bell notes (a fifth), long gentle tail"""
    n = int(dur * SR); x = []
    for i in range(n):
        t = i / SR; v = 0.0
        for f0, t0, amp in ((880.0, 0.0, 0.55), (1318.5, 0.11, 0.45)):
            if t >= t0:
                u = t - t0
                v += amp * (math.sin(2 * math.pi * f0 * u) + 0.25 * math.sin(2 * math.pi * f0 * 2.76 * u) * math.exp(-u * 9)) * math.exp(-u * 3.2) * min(1, u / 0.004)
        x.append(v)
    return norm(lowpass(x, 7000), -9)


SOUNDS = {"pop": (pop, "a pin lands on the map"), "tick": (tick, "an info card arrives"),
          "whoosh": (whoosh, "map cuts into real footage (the sound peaks AT its end: place end = cut)"),
          "chime": (chime, "end card / save prompt")}


def make(d):
    os.makedirs(d, exist_ok=True); gap = int(0.25 * SR); buf, items, off = [], [], 0
    for name, (fn, use) in SOUNDS.items():
        x = fn(); items.append({"name": name, "src": round(off / SR, 4), "dur": round(len(x) / SR, 4), "use": use,
                                "peak_dbfs": round(20 * math.log10(max(abs(v) for v in x)), 1)})
        buf += x + [0.0] * gap; off += len(x) + gap
    wp = os.path.join(d, "ui_sheet.wav")
    with wave.open(wp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767, int(v * 32767)))) for v in buf))
    man = {"file": wp, "durationUs": round(len(buf) / SR * 1e6), "sample_rate": SR, "kind": "sfx",
           "licence": "original", "source": "synthesized by sfx.py (code only, no samples)", "sounds": items}
    json.dump(man, open(os.path.join(d, "ui_sheet.json"), "w"), indent=1)
    return man


def load(manifest):
    m = json.load(open(os.path.expanduser(manifest)))
    if m.get("licence") in (None, "", "UNVERIFIED"): sys.exit(f"{manifest}: no licence -> not used")
    return m


def hits(man, cues, volume=0.35):
    """cues [(name, at_s)] -> spec "sfx" block; a whoosh is placed so it ENDS at its cue (the cut)"""
    by = {s["name"]: s for s in man["sounds"]}; out = []
    for name, at in cues:
        s = by.get(name)
        if not s: continue
        t = at - s["dur"] if name == "whoosh" else at
        if t < 0: continue
        out.append({"at": round(t, 3), "src": s["src"], "dur": s["dur"], "name": name})
    return {"path": man["file"], "durationUs": man["durationUs"], "volume": volume, "licence": man["licence"],
            "hits": sorted(out, key=lambda h: h["at"])}


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("make", "list"): sys.exit(__doc__)
    if sys.argv[1] == "make": m = make(sys.argv[2])
    else: m = load(os.path.join(sys.argv[2], "ui_sheet.json"))
    for s in m["sounds"]: print(f"{s['name']:7s} {s['src']:7.3f}s  {s['dur']:.3f}s  peak {s['peak_dbfs']} dBFS  {s['use']}")
