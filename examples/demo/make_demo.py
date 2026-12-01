"""Demo project: turns the synthetic test clip into a full spec (shots, roles, route, subtitles, progress bar, arrow
badge, recap card, narration). Shows the format a director (Claude) writes per video — not a template to reuse.
usage: python3 -I examples/demo/make_demo.py <video.mp4> <project_dir> [lang en|zh-TW|ja]"""
import json, os, runpy, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
S = os.path.join(REPO, "skills", "video-director", "scripts")
K = runpy.run_path(os.path.join(S, "design_kit.py")); C = runpy.run_path(os.path.join(S, "studio_config.py"))["load"]()
video, P = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); lang = sys.argv[3] if len(sys.argv) > 3 else "en"
for d in ("specs", "voice", "graphics", "work"): os.makedirs(os.path.join(P, d), exist_ok=True)
probe = json.loads(subprocess.run([os.path.join(S, "bin", "probe_media"), video], capture_output=True, text=True, check=True).stdout)
src = {k: probe[k] for k in ("path", "durationUs", "width", "height")}
T, render = K["T"], K["render"]; G = os.path.join(P, "graphics", "demo")
L = {"en": ["From the station: one turn!", "Walk straight.", "Keep going.", "Turn left here.", "The shop is right there.", "Here's the route. Screenshot it!"],
     "zh-TW": ["從車站出發，只轉一次彎！", "先直走", "繼續直走", "在這裡左轉", "店就在這裡", "路線整理好了，截圖收藏！"],
     "ja": ["駅から曲がるのは一回だけ！", "まっすぐ進みます", "そのまま直進", "ここで左へ", "お店はここ", "ルートはこれ。スクショ保存！"]}[lang]
SH = [(0.0, 3.0, 1.0, "hook"), (3.0, 3.0, 1.2, "walk"), (6.5, 3.0, 1.5, "straight"), (11.0, 3.0, 1.2, "turn"),
      (15.0, 3.0, 1.0, "arrival"), (18.5, 4.0, 0.8, "card")]
font = C["brand"].get("fonts", {}).get(lang)
s = {"sources": [src], "max_sec": 35, "lang": lang, "stroke": None, "keywords": [], "graphics": [], "texts": [],
     "shots": [{"src": a, "dur": d, "speed": sp, "file": 0, "volume": 0, "role": r} for a, d, sp, r in SH],
     "route": [{"shot": 1, "landmark": "Station exit", "action": "straight"}, {"shot": 3, "landmark": "Corner", "action": "left"},
               {"shot": 4, "landmark": "SAMPLE SHOP", "action": "arrive"}],
     "design_overrides": {"shot lengths": "recap card held 4 s", "busy frame": "recap card is a designed info graphic"}}
if font and os.path.exists(font): s["font"] = font
for i in (1, 2, 3, 4):
    items, ptx = K["progress"](min(i, 2) if i < 4 else 2, 2, label="GOAL" if i == 4 else f"STEP {1 if i < 3 else 2}/2")
    s["graphics"].append({"png": render(G, f"prog_{i}", K["scrim"](0, 560, "99") + items), "shot": i})
    for o in ptx: o["shot"] = i
    s["texts"] += ptx
s["graphics"].append({"png": render(G, "arrow_left_3", K["arrow_badge"]("left")), "shot": 3, "glayer": 1})
items, ctx = K["route_card"]([("Station exit · straight", "up", False), ("Corner · left", "left", False), ("SAMPLE SHOP", None, True)],
                             "Station → Sample Shop", "Screenshot this route")
s["graphics"].append({"png": render(G, "route_card", items), "shot": 5})
for o in ctx: o["shot"] = 5; o["why"] = "route card: information graphic"
s["texts"] += ctx
for i, v in enumerate(L):
    s["texts"].append(T(v, 540, 1400 if i == 0 else 330 if i < 5 else 380, 48, shot=i, shadow=True, layer=0))
json.dump(s, open(os.path.join(P, "work", "DEMO_v1.base.json"), "w"), ensure_ascii=False, indent=1)
json.dump({"lang": lang, "lines": [{"shots": [i, i], "text": v, "lead": 0.15} for i, v in enumerate(L)]},
          open(os.path.join(P, "voice", "DEMO_v1.narration.json"), "w"), ensure_ascii=False, indent=1)
print("demo spec ->", os.path.join(P, "work", "DEMO_v1.base.json"))
