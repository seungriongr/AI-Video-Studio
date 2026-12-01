# Clean Guide 简洁导航 — status: built (first production project)
Learned from: 210k-view IG reference (aesthetic only) + user "提高一下审美观" (2026-11-30).
Choose when: the video's job is "get me there" and the footage is a walking POV.

## Visual system (max 3 text layers)
- Layer 0 subtitle: one short line per shot, white, scale 0.56, y 0.5 (upper third), stroke 0.06, no keyword colour.
  Move it (e.g. y −0.5) when visual QA says it covers a sign the viewer should read.
- Layer 1 title: big 3D 花字 only at opening + arrival (+ answer reveal in quiz hooks): scale ~1.1, y 0.05 / 0.25.
- Layer 2 arrows: only at real turns + arrival (3–4 per video), y −0.3, glyph ← → with 花字 at scale 3.2
  (status unverified) or a library arrow sticker. Never an arrow whose direction contradicts confirmed route truth. A camera pan conflict is a review signal, not proof.
- No badges, landmark cards, decorative stickers.

## Structure & pacing
- Opening = destination shot (so the title can be "從9號出口走到這裡" / "EXIT 9 TO HERE": title must match the image).
- Exit → walk → 3 turns → arrival; shots 2–3 s; speed ≤ 1.8×.
- Seamless loop: opening shot starts where the last shot ends (qa.py loop seam must PASS).

## Resources
复古黄色立体字体 / black and yellow / ART EN Effect Grey Multicolor Simple (titles); zh-hant/ja fonts contain arrows.
Template: `../../specs/make_clean_example.py` (generates TW/JA/EN specs from narration files).
