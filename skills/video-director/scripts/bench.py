#!/usr/bin/env python3
"""Quality bench: blind comparison of two or more built drafts of the same footage (old vs new, or directions).

usage: python3 -I bench.py <draft_A> <draft_B> [<draft_C> …] <out_dir> [--fps 15]
Writes into <out_dir> (refuses an existing, non-empty folder):
  X.mp4, Y.mp4 (, Z.mp4 …)  motion previews (preview.py; approximation, labelled on every frame)
  X_strip.jpg …               one frame per second
  brief.md                what the blind reviewer gets (no draft names, no version numbers)
  .key.json               which of X/Y is A/B — NOT for the reviewer; read it only after the verdicts
An upgrade counts only when the blind review AND the user prefer the new version (QUALITY_FIRST.md).
"""
import json, os, random, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preview  # noqa: E402

BRIEF = """# Blind comparison

{n} cuts of the same footage: {names}. You do not know which one is newer or whose it is, and that is on purpose.

Files: `<letter>.mp4` (motion previews) and `<letter>_strip.jpg` (one frame per second) for each cut.
The previews are approximations: 花字 looks, CapCut animations, transitions and filters are not drawn.
Judge what IS visible: story, rhythm, composition, typography, information design, motion of the drawn graphics and sound.

Use the critique method in `references/critique.md`. You judge quality, not anyone's agreement; known owner preferences,
if given, are context you may argue against with visible reasons. For each cut:
1. The first 3 seconds: would a scrolling viewer stop? Why?
2. Rhythm, emotion, clarity of the route and the service, the ending.
3. The weakest 3 moments, each with timestamp, what you see, and a better solution.
Then: rank the cuts, say by how much (slight / clear / large), and give the single decisive reason.
Do not average scores into a verdict; a cut can win on one decisive quality.
"""


def main():
    a = sys.argv[1:]
    fps = float(a[a.index("--fps") + 1]) if "--fps" in a else 15
    a = [x for i, x in enumerate(a) if x != "--fps" and (i == 0 or a[i - 1] != "--fps")]
    if len(a) < 3 or a[0] in ("-h", "--help"): sys.exit(__doc__)
    drafts, out = [os.path.abspath(x.rstrip("/")) for x in a[:-1]], os.path.abspath(a[-1].rstrip("/"))
    if len(drafts) > 6: sys.exit("FAIL: at most 6 cuts")
    if os.path.isdir(out) and os.listdir(out): sys.exit(f"FAIL: {out} is not empty (use a new folder)")
    os.makedirs(out, exist_ok=True)
    pair = list(zip("ABCDEF", drafts))
    random.SystemRandom().shuffle(pair)
    labels = "XYZUVW"[:len(pair)]
    key = {"created": time.strftime("%Y-%m-%d %H:%M:%S")}
    for lab, (side, d) in zip(labels, pair):
        job, msg = preview.render(d, os.path.join(out, f"{lab}.mp4"), label=lab, fps=fps)
        preview.strip(os.path.join(out, f"{lab}.mp4"), os.path.join(out, f"{lab}_strip.jpg"), job["duration"])
        key[lab] = {"side": side, "draft": os.path.basename(d), "duration": round(job["duration"], 2)}
        print(f"{lab}: {msg.split(' -> ')[0]}")
    json.dump(key, open(os.path.join(out, ".key.json"), "w"), indent=1)
    names = ", ".join(f"**{x}**" for x in labels)
    open(os.path.join(out, "brief.md"), "w").write(BRIEF.replace("{n}", {2: "Two", 3: "Three"}.get(len(labels), str(len(labels)))).replace("{names}", names))
    print(f"bench ready -> {out}  (assignment sealed in .key.json; read it only after the verdicts)")


if __name__ == "__main__": main()
