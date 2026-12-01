# Negative Space Intelligence (2026-12-01)

Empty space is a design material. The job is to tell **natural negative space** (keep) from **dead space** (improve
locally with information), and to keep the video's information density rhythmic — not to fill every gap.

## Measure (automatic)
`qa.py <draft> --spec <spec>` renders one keyframe per shot and runs `space.py`:
- detail grid 16×8 (edge density of the composed picture incl. graphics), attention heat 16×8, faces, readable signs,
  existing overlays → **empty cell** = detail < 0.12, attention < 0.30, nothing on it;
- per shot: empty share, largest empty rectangle (share of the safe area 120–1560 px, minus the IG right column),
  information density (overlay count), and the **density curve** across the video.

## Judge (director, with space.py's verdict as the first opinion)
| Natural — keep | Dead — improve |
|---|---|
| hook / arrival / card / brand shots (space frames the promise, isolates the destination, is the brand field) | walking, straight-ahead or approach shots |
| sky, uniform background around the focal subject | a large block of road/floor/wall with nothing to read |
| a calm beat after a dense moment (rhythm) | a dip in the density curve between richer neighbours |
| small scattered gaps | largest empty block ≥ 18 % of the safe area or ≥ 28 % empty (calibrated on a real review of a straight-ahead walking shot) |
The verdict is a default (L2). Write a reason in the spec to keep a dead-looking space on purpose.

## Fill (only dead space, only with meaning) — `space_fill.py`
Vocabulary, in order of preference, chosen from the shot's role and the confirmed `route` in the spec:
1. **Next landmark** chip ("下一個 · 7-Eleven 右轉") — tells the viewer what to look for (route facts only).
2. **Motion along the path** — route-trail chevrons lighting up in sequence (consecutive PNG frames on a graphics
   track) for straight shots; same colours/shape language as the arrow badges.
3. **Progress cue** — when the shot sits between steps, reinforce STEP n/N (already in the bar; don't duplicate).
4. A CapCut library sticker/animation **only** if it carries information or the style needs it (e.g. a verified arrow
   with loop animation) — never decoration to fill area.
Rules: inside the empty block; never over faces, signs or the subject; one group per shot; same style and column
in consecutive filled shots (visual continuity); every element editable and marked `fill: true` + `why`.

## Rhythm
Read the density curve like music: hook (high) → walk (steady) → turn (accent) → arrival (release) → card (dense)
→ brand (calm field). Fill dips that feel like dead air; keep pauses that feel like breathing.

## Spec fields
`shots[i].role` (hook | walk | straight | approach | turn | arrival | card | brand) and
`route: [{"shot": 4, "landmark": "POP MART", "action": "左轉"}, …]` (confirmed facts only).
