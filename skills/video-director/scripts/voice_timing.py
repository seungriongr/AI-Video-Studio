#!/usr/bin/env python3
"""Voice-driven section timing: let the real voice decide how long each section of a video lasts.

For formats whose length is free (e.g. Mode B area-discovery pages), the picture should follow the narration — not the
other way round, and never by speeding the voice up. This reads the narration plan (which line belongs to which
section/shot) and the measured per-row SRT of the real voice (`srt_split.py` output), and writes the section start
times: every section starts `lead` seconds before its first line is heard, the first section lasts at least
`--first-min`, and the video ends `--tail` seconds after the last word.

usage: python3 -I voice_timing.py <narration.json> <rows.srt> <out.json> [--lead 0.15] [--first-min 1.8]
                                   [--tail 0.9] [--min-section 1.2] [--max-sec 35] [--rows-out rows.json]
                                   [--hold SECTION=SECONDS,...]   (a pause before a section; the voice is never stretched)
  narration.json: {"lines": [{"shots": [a, b], "text": "..."}]}   (the voice_script.py input)
  rows.srt:       one cue per subtitle row, timed on the real voice (srt_split.py output)
  out.json:       {"starts": [section start s ...], "dur": s, "lines": [{start, end, section, text}], ...}
  rows-out:       the measured rows as voice_fit.py's plan ([{start, end, text}]; end = end of the row's section) plus
                  the same rows as <rows-out>.srt for voice_fit --srt. With sections cut from the voice the plan IS the
                  real read, so voice_fit places every row where it was spoken (natural pauses kept). Rows shorter than
                  0.9 s / 3 characters are merged into a neighbour of the same line (no flashing subtitles).

   or: python3 -I voice_timing.py --place <fitted_spec.json> <timing.json> <out_spec.json>
  After voice_fit.py: replace its per-row voice segments by ONE continuous clip per narration line, at the line's real
  time in the voice file (sections were cut from that same clock, so the read stays exactly as spoken: no shifted
  pauses, no cut inside a word). Subtitles from voice_fit keep their timing; if the spec has "subtitle_style" (a text
  object without text/at/dur), every voice subtitle takes that look (texts with "layout": "fixed" are titles, untouched).
  Each clip runs to the next line's start.
Fails (exit 1) when the text differs, a section would be shorter than --min-section, or the video exceeds --max-sec.
Writes only <out.json>; refuses to overwrite.
"""
import difflib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from srt_split import norm, parse_srt  # noqa: E402


def line_times(lines, cues, owner=None):
    """Group consecutive SRT rows into narration lines by their text. Returns [(start, end)] per line;
    fills `owner` (if given) with the line index of every row."""
    out, k = [], 0
    for li, ln in enumerate(lines):
        want, got, start = norm(ln["text"]), "", None
        while len(got) < len(want):
            if k >= len(cues): raise ValueError(f"voice ends before line '{ln['text']}'")
            a, b, t = cues[k]; k += 1
            if owner is not None: owner.append(li)
            start = a if start is None else start
            got += norm(t); end = b
        if got != want: raise ValueError(f"SRT rows '{got}' do not match line '{want}'")
        out.append((start, end))
    if k != len(cues): raise ValueError(f"{len(cues) - k} SRT rows left after the last line")
    return out


def timing(lines, cues, lead=0.15, first_min=1.8, tail=0.9, min_section=1.2, max_sec=35.0, hold=None):
    """hold = {section: seconds}: a pause before that section (e.g. let a "save this" frame breathe). The voice is
    never stretched: later lines simply start later (each line keeps its own time in the file as "src")."""
    raw = line_times(lines, cues); hold = hold or {}
    sh = [sum(v for k, v in hold.items() if ln["shots"][0] >= k) for ln in lines]
    lt = [(a + d, b + d) for (a, b), d in zip(raw, sh)]
    n = max(ln["shots"][1] for ln in lines) + 1
    starts = [None] * n; starts[0] = 0.0
    for ln, (a, _) in zip(lines, lt):
        s = ln["shots"][0]
        if s and starts[s] is None: starts[s] = max(0.0, a - lead)
    for i in range(1, n):                       # a section without its own line starts where the previous one would end
        if starts[i] is None: raise ValueError(f"section {i} has no narration line (give it one or merge it)")
    if n > 1 and starts[1] < first_min: starts[1] = first_min
    dur = round(lt[-1][1] + tail, 3)
    bounds = starts + [dur]
    errs = [f"section {i} is {bounds[i + 1] - bounds[i]:.2f}s (< {min_section}s)" for i in range(n)
            if bounds[i + 1] - bounds[i] < min_section - 1e-6]
    if dur > max_sec: errs.append(f"video would be {dur:.2f}s (> {max_sec}s): shorten the narration")
    if errs: raise ValueError("; ".join(errs))
    return {"starts": [round(x, 3) for x in starts], "dur": dur, "lead": lead, "parameters": {"first_min":first_min,"tail":tail,"min_section":min_section,"max_sec":max_sec}, "hold": {str(k): v for k, v in hold.items()},
            "lines": [{"start": round(a, 3), "end": round(b, 3), "src": round(r[0], 3), "src_end": round(r[1], 3),
                       "section": ln["shots"][0], "text": ln["text"]} for ln, (a, b), r in zip(lines, lt, raw)]}


def plan_rows(lines, cues, t, min_dur=0.9, min_chars=3):
    """Rows for voice_fit: real start, plan end = end of the row's section (the honest 'shot window').
    A row shorter than min_dur s or min_chars units ('B、', 'A,') is merged into its neighbour inside the same line,
    so no subtitle flashes for a fraction of a second. Returns [(start, end_spoken, plan_end, text)]."""
    owner = []; line_times(lines, cues, owner)
    cjk = any(re.search(r"[\u3040-\u30ff\u3400-\u9fff]", c[2]) for c in cues)
    cap, sep = (18, "") if cjk else (44, " ")
    rows = [[a, b, x, owner[i]] for i, (a, b, x) in enumerate(cues)]
    i = 0
    while i < len(rows):
        a, b, x, li = rows[i]
        short = b - a < min_dur or len(norm(x)) <= min_chars
        ends_sentence = bool(re.search(r"[.?!。？！]\s*$", x))     # "Go A." belongs to the question before it
        if short and ends_sentence and i > 0 and rows[i - 1][3] == li and len(rows[i - 1][2] + x) <= cap:
            rows[i - 1] = [rows[i - 1][0], b, rows[i - 1][2] + sep + x, li]; del rows[i]; continue
        if short and i + 1 < len(rows) and rows[i + 1][3] == li and len(x + rows[i + 1][2]) <= cap:
            rows[i + 1] = [a, rows[i + 1][1], x + sep + rows[i + 1][2], li]; del rows[i]; continue
        if short and i > 0 and rows[i - 1][3] == li and len(rows[i - 1][2] + x) <= cap:
            rows[i - 1] = [rows[i - 1][0], b, rows[i - 1][2] + sep + x, li]; del rows[i]; continue
        i += 1
    ends = t["starts"][1:] + [t["dur"]]
    shift = {i: ln["start"] - ln.get("src", ln["start"]) for i, ln in enumerate(t["lines"])}
    # (start, end, plan_end, text) on the video clock + (start, end) in the voice file (for voice_fit --srt)
    return [(a + shift[li], b + shift[li], ends[lines[li]["shots"][1]], x, a, b) for a, b, x, li in rows]


def ts(x):
    ms = round(x * 1000); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def place(fitted, t):
    """Voice segments = one per narration line, contiguous, at their true time in the voice file."""
    v = fitted["voice"]; wav = v["durationUs"] / 1e6
    ls = t["lines"]; out = []
    for i, ln in enumerate(ls):
        src = 0.0 if i == 0 else ln.get("src", ln["start"])
        at = 0.0 if i == 0 else ln["start"]
        nxt = ls[i + 1].get("src", ls[i + 1]["start"]) if i + 1 < len(ls) else min(wav, ln.get("src_end", ln["end"]) + 0.3)
        out.append({"at": round(at, 3), "src": round(src, 3), "dur": round(nxt - src, 3), "text": ln["text"]})
    v["segments"] = out; v.setdefault("fit", {})["placement"] = "continuous per line (voice_timing --place)"
    style = fitted.get("subtitle_style")          # optional: the spec's own subtitle look (position, size, stroke)
    if style:
        rows = {norm(r["text"]) for r in t.get("rows", [])} or None
        for tx in fitted["texts"]:
            if tx.get("layout") == "fixed" or (rows is not None and norm(tx["text"]) not in rows): continue
            keep = {k: tx[k] for k in ("text", "at", "dur") if k in tx}
            base = {k: v for k, v in style.items() if k != "by_time"}
            for w in style.get("by_time", []):      # e.g. white on the photo cover, ink on a light map
                if w["from"] <= tx.get("at", 0) + 0.06 < w["to"]: base.update(w["set"])
            tx.clear(); tx.update({**base, **keep})
    tidy_subtitles(fitted, t)
    return fitted


def tidy_subtitles(sp, t, bridge=0.8):
    """Voice subtitles only: (1) drop one that repeats a fixed title on screen at the same time (the cover says it
    already); (2) bridge pauses shorter than `bridge` s so a subtitle does not blink off mid-sentence."""
    rows = {norm(r["text"]) for r in t.get("rows", [])}
    fixed = [x for x in sp["texts"] if x.get("layout") == "fixed"]
    sub = lambda x: x.get("layout") != "fixed" and norm(x["text"]) in rows
    span = lambda x: (x.get("at", 0), x.get("at", 0) + x.get("dur", 0))
    same = lambda a, b: a == b or (len(a) >= 8 and a in b) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8   # "and" vs "&"
    dup = [x for x in sp["texts"] if sub(x) and any(same(norm(x["text"]), norm(f["text"])) and span(f)[0] < span(x)[1]
                                                     and span(x)[0] < span(f)[1] for f in fixed)]
    sp["texts"] = [x for x in sp["texts"] if not any(x is d for d in dup)]
    subs = sorted((x for x in sp["texts"] if sub(x)), key=lambda x: x["at"])
    for a, b in zip(subs, subs[1:]):
        gap = b["at"] - (a["at"] + a["dur"])
        if 0 < gap < bridge: a["dur"] = round(b["at"] - 0.03 - a["at"], 3)
    total = sum(s["dur"] for s in sp["shots"])
    for seg in sp.get("voice", {}).get("segments", []):      # the clip's last subtitle stays until the clip ends
        end = seg["at"] + seg["dur"]
        inside = [x for x in subs if seg["at"] - 0.06 <= x["at"] < end]
        if not inside: continue
        x = inside[-1]; nxt = [y["at"] for y in subs if y["at"] > x["at"]]
        lim = min([end] + [n - 0.03 for n in nxt] + [total])
        if x["at"] + x["dur"] < lim: x["dur"] = round(lim - x["at"], 3)
    return sp


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--place":
        fp, tp, op = sys.argv[2:]
        if os.path.exists(op): sys.exit(f"FAIL: {op} exists (write a new name)")
        sp = place(json.load(open(fp, encoding="utf-8")), json.load(open(tp, encoding="utf-8")))
        json.dump(sp, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"OK {len(sp['voice']['segments'])} continuous voice clips -> {op}"); return
    opts = {k: v for k, v in zip(sys.argv[1:], sys.argv[2:]) if k.startswith("--")}
    rows_out = opts.pop("--rows-out", None)
    hold = {int(k): float(v) for k, v in (x.split("=") for x in opts.pop("--hold", "").split(",") if x)}
    opts = {k: float(v) for k, v in opts.items()}
    pos = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and not sys.argv[i - 1].startswith("--")]
    if len(pos) != 3: sys.exit(__doc__)
    nar, srt, out = pos
    if os.path.exists(out): sys.exit(f"FAIL: {out} exists (write a new name)")
    kw = {k: opts[f"--{k.replace('_', '-')}"] for k in ("lead", "first_min", "tail", "min_section", "max_sec")
          if f"--{k.replace('_', '-')}" in opts}
    if rows_out and os.path.exists(rows_out): sys.exit(f"FAIL: {rows_out} exists (write a new name)")
    cues = parse_srt(open(srt, encoding="utf-8").read())
    try:
        t = timing(json.load(open(nar, encoding="utf-8"))["lines"], cues, hold=hold, **kw)
    except ValueError as e:
        sys.exit(f"FAIL: {e}")
    if rows_out:
        rows = plan_rows(json.load(open(nar, encoding="utf-8"))["lines"], cues, t)
        t["rows"] = [{"start": round(a, 3), "end": round(b, 3), "text": x} for a, b, _, x, _, _ in rows]
        json.dump([{"start": round(a, 3), "end": round(pe, 3), "text": x} for a, _, pe, x, _, _ in rows],
                  open(rows_out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        with open(os.path.splitext(rows_out)[0] + ".srt", "w", encoding="utf-8") as f:
            for i, (_, _, _, x, a, b) in enumerate(rows, 1): f.write(f"{i}\n{ts(a)} --> {ts(b)}\n{x}\n\n")
        print(f"rows: {len(cues)} -> {len(rows)} (short rows merged) -> {rows_out} + .srt (pass it to voice_fit --srt)")
    json.dump(t, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"OK {len(t['starts'])} sections, {t['dur']}s -> {out}")
    for i, s in enumerate(t["starts"]):
        e = (t["starts"] + [t["dur"]])[i + 1]
        print(f"  section {i}: {s:6.2f} – {e:6.2f}  ({e - s:.2f}s)")


if __name__ == "__main__":
    main()
