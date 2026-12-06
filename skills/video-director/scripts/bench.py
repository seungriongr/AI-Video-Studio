#!/usr/bin/env python3
"""Quality bench: blind old-vs-new comparison of two built drafts of the same footage.

usage: python3 -I bench.py <draft_A> <draft_B> <out_dir> [--fps 15]
Writes into <out_dir> (refuses an existing, non-empty folder):
  X.mp4, Y.mp4            motion previews (preview.py; approximation, labelled on every frame)
  X_strip.jpg, Y_strip.jpg one frame per second
  brief.md                what the blind reviewer gets (no draft names, no version numbers)
  .key.json               which of X/Y is A/B — NOT for the reviewer; read it only after the verdicts
An upgrade counts only when the blind review AND the user prefer the new version (QUALITY_FIRST.md).
"""
import json, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preview  # noqa: E402

BRIEF = """# Blind comparison

Two cuts of the same footage: **X** and **Y**. You do not know which one is newer, and that is on purpose.

Files: `X.mp4`, `Y.mp4` (motion previews), `X_strip.jpg`, `Y_strip.jpg` (one frame per second).
The previews are approximations: 花字 looks, CapCut animations, transitions and filters are not drawn.
Judge what IS visible: story, rhythm, composition, typography, information design, motion of the drawn graphics and sound.

Use the critique method in `references/critique.md`. You judge quality, not anyone's agreement; known owner preferences,
if given, are context you may argue against with visible reasons. For each cut:
1. The first 3 seconds: would a scrolling viewer stop? Why?
2. Rhythm, emotion, clarity of the route and the service, the ending.
3. The weakest 3 moments, each with timestamp, what you see, and a better solution.
Then: which cut is better overall, by how much (slight / clear / large), and the single decisive reason.
Do not average scores into a verdict; a cut can win on one decisive quality.
"""


def main():
    a = sys.argv[1:]
    if len(a) < 3 or a[0] in ("-h", "--help"): sys.exit(__doc__)
    A, B, out = (os.path.abspath(x.rstrip("/")) for x in a[:3])
    fps = float(a[a.index("--fps") + 1]) if "--fps" in a else 15
    if os.path.isdir(out) and os.listdir(out): sys.exit(f"FAIL: {out} is not empty (use a new folder)")
    os.makedirs(out, exist_ok=True)
    pair = [("A", A), ("B", B)]
    random.SystemRandom().shuffle(pair)
    key = {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "X": None, "Y": None}
    for lab, (side, d) in zip("XY", pair):
        job, msg = preview.render(d, os.path.join(out, f"{lab}.mp4"), label=lab, fps=fps)
        preview.strip(os.path.join(out, f"{lab}.mp4"), os.path.join(out, f"{lab}_strip.jpg"), job["duration"])
        key[lab] = {"side": side, "draft": os.path.basename(d), "duration": round(job["duration"], 2)}
        print(f"{lab}: {msg.split(' -> ')[0]}")
    json.dump(key, open(os.path.join(out, ".key.json"), "w"), indent=1)
    open(os.path.join(out, "brief.md"), "w").write(BRIEF)
    print(f"bench ready -> {out}  (X/Y assignment sealed in .key.json; read it only after the verdicts)")


if __name__ == "__main__": main()
