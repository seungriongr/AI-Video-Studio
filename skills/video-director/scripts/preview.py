#!/usr/bin/env python3
"""Motion preview of a built CapCut draft (read-only): a small MP4 to watch rhythm, motion and sound.

usage: python3 -I preview.py <draft_dir> [out.mp4] [--label A] [--fps 15] [--width 540] [--strip strip.jpg]
  default out: <scratch>/preview/<draft name>.mp4 ; --strip also writes a 1-frame-per-second contact sheet.
This is an approximation (bin/preview_render): footage with speed, designed graphic layers (incl. frame-by-frame
motion), texts with the real font and the calibrated size model, sticker previews, every audio track at its volume.
Not simulated: 花字 looks, CapCut animations, transitions, filters. Every frame carries a "preview" label when
--label is given. Never call it a CapCut render or an export check.
"""
import json, os, runpy, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin")
K = 6.3                                         # calibrated px per font-size unit (same model as qa.py)
US = 1e6


def model(draft):
    """draft_info.json -> preview job (shots, overlays, audio). Pure apart from reading the draft and library."""
    j = json.load(open(os.path.join(draft, "draft_info.json")))
    M = j["materials"]
    by = {m["id"]: (k, m) for k, l in M.items() if isinstance(l, list) for m in l if isinstance(m, dict) and "id" in m}
    vids = [t for t in j["tracks"] if t["type"] == "video"]
    main_v = vids[0]
    shots = []
    for s in main_v["segments"]:
        m = by[s["material_id"]][1]
        shots.append({"t0": s["target_timerange"]["start"] / US, "dur": s["target_timerange"]["duration"] / US, "src": m["path"],
                      "s0": s["source_timerange"]["start"] / US, "speed": s.get("speed", 1.0),
                      "scale": (s.get("clip") or {}).get("scale", {}).get("x", 1.0), "volume": s.get("volume", 1.0)})
    overlays, audio = [], []
    for ti, t in enumerate(j["tracks"]):
        for s in t["segments"]:
            k, m = by[s["material_id"]]
            a, d = s["target_timerange"]["start"] / US, s["target_timerange"]["duration"] / US
            cl = s.get("clip") or {}
            base = {"t0": a, "t1": a + d, "x": cl.get("transform", {}).get("x", 0), "y": cl.get("transform", {}).get("y", 0),
                    "scale": cl.get("scale", {}).get("x", 1), "rot": cl.get("rotation", 0)}
            if t["type"] == "text":
                c = json.loads(m["content"]); st = c["styles"][0]
                col = st.get("fill", {}).get("content", {}).get("solid", {}).get("color", [1, 1, 1])
                overlays.append(dict(base, kind="text", text=c["text"], maxw=m.get("line_max_width", 0.82), size=st.get("size", 15),
                                     font=(st.get("font") or {}).get("path"), color="#%02X%02X%02X" % tuple(int(v * 255) for v in col[:3])))
            elif t["type"] == "video" and t is not main_v:
                overlays.append(dict(base, kind="image", img=m.get("path")))
            elif t["type"] == "sticker":
                overlays.append(dict(base, kind="sticker", img=None, name=m.get("name")))
            elif t["type"] == "audio":
                audio.append({"path": m.get("path"), "t0": a, "dur": d, "s0": s["source_timerange"]["start"] / US,
                              "speed": s.get("speed", 1.0), "volume": s.get("volume", 1.0)})
    return {"canvas": [j["canvas_config"]["width"], j["canvas_config"]["height"]], "k": K,
            "duration": j["duration"] / US, "shots": shots, "overlays": overlays, "audio": audio}


def render(draft, out, label="", fps=15, width=540):
    job = model(draft)
    job.update(out=os.path.abspath(out), label=label, fps=fps, width=width)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    jp = os.path.abspath(out) + ".job.json"
    json.dump(job, open(jp, "w"), ensure_ascii=False)
    r = subprocess.run([os.path.join(BIN, "preview_render"), jp], capture_output=True, text=True, timeout=600)
    os.remove(jp)
    if r.returncode: raise RuntimeError("preview_render failed: " + (r.stderr or r.stdout)[-600:])
    return job, r.stdout.strip()


def strip(video, out, duration, step=1.0, width=200):
    """one frame every `step` seconds of the preview -> contact sheet (bin/frames_sheet)."""
    ts = [f"{x * step + 0.05:.2f}" for x in range(int(duration / step) + 1) if x * step + 0.05 < duration]
    r = subprocess.run([os.path.join(BIN, "frames_sheet"), video, out, str(width), *ts], capture_output=True, text=True)
    if r.returncode: raise RuntimeError("frames_sheet failed: " + (r.stderr or r.stdout)[-300:])
    return out


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): sys.exit(__doc__)
    opt = lambda k, v: a[a.index(k) + 1] if k in a else v
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    draft = os.path.abspath(pos[0].rstrip("/"))
    if len(pos) > 1: out = pos[1]
    else:
        C = runpy.run_path(os.path.join(HERE, "studio_config.py"))["load"]()
        out = os.path.join(C["scratch"], "preview", os.path.basename(draft) + ".mp4")
    job, msg = render(draft, out, opt("--label", ""), float(opt("--fps", 15)), float(opt("--width", 540)))
    print(msg)
    if "--strip" in a: print("strip ->", strip(out, opt("--strip", None), job["duration"]))


if __name__ == "__main__": main()
