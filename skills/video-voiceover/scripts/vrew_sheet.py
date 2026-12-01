#!/usr/bin/env python3
"""voice_script.py output (.json) -> Vrew clip sheet in the user's layout (start + length, voice, subtitle).
Usage: python3 -I vrew_sheet.py <out_prefix> "<voice name>"   (writes <out_prefix>.vrew_sheet.md)"""
import json, re, sys
pre, voice = sys.argv[1], sys.argv[2]
rows = json.load(open(pre + ".json"))
def escape(s): return s.replace("|", "\\|").replace("\n", " ")
if any(r["end"] <= r["start"] or r["end"]-r["start"] > 3.001 for r in rows):
    sys.exit("FAIL: invalid or >3s clip; regenerate via V3 voice_script.py")
out = [f"# {pre.split('/')[-1]} — Vrew clips (AI 목소리: {voice})", "",
       "| 클립 | 시작 + 길이 | AI 목소리 | 자막 |", "|---|---|---|---|"]
for i, r in enumerate(rows, 1):
    st, d = r["start"], r["end"] - r["start"]
    sub = re.sub(r"[。．.]+$", "", r["text"]).strip()  # subtitles drop the final period, keep ! ?
    out.append(f"| {i} | {int(st // 60):02d}:{st % 60:05.2f} + {d:.2f}초 | {escape(r['text'])} | {escape(sub)} |")
open(pre + ".vrew_sheet.md", "w").write("\n".join(out) + "\n")
print(f"OK {len(rows)} clips -> {pre}.vrew_sheet.md")
