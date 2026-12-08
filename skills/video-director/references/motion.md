# Motion language

Motion should carry meaning: it tells the viewer where to look, what belongs together and what matters now. The numbers below are good starting points, not limits. When a choice works better on screen, keep it and write the reason in the spec (`why` / `design_overrides`).

## Timing (at 30 fps)
| Use | Duration | Note |
|---|---|---|
| Small UI element in or out (chip, label) | 0.2–0.35 s | Exits a little faster than entrances |
| Headline or card entrance | 0.35–0.6 s | Then let it **settle**: hold still for at least 0.3 s before anything else moves |
| Route line drawing on, progress | 0.6–1.2 s | Linear speed reads as mechanical; ease in and out |
| Peak moment (gag, reveal) | the beat needs room | A hold, a near-freeze or a short silence costs 0.3–0.8 s and pays back in attention |
| Stagger between grouped items | 0.05–0.12 s | Items sharing one movement read as one group |

## Easing
- Things that **arrive** decelerate: ease-out. Things that **leave** accelerate: ease-in.
- Real objects overshoot a little: a 3–8 % overshoot for a playful brand, none for a calm one.
- One easing family per video. If every element gets a different curve, the result looks noisy.

## Reading time
- A text needs about **0.4 s + its reading time** (zh 6 chars/s, ja 8, en 15 chars/s) after it has finished arriving.
- A key line should be on screen long enough to be read **twice**.
- Do not move text while it is being read. Move the picture behind it instead.

## Rhythm
- Fix the edit points first (actions, steps, voice pauses), then add motion that supports them.
- Alternate the density. A fast connecting walk (speed ramp, little text) makes the following calm decision point feel clearer. Even pacing flattens both.
- Change something at about 40–75 % of the video (a hinge): a sound drop, a speed change, a new graphic language, a joke. It renews attention just when it would fade.
- Cut on movement: the start of a step, a turn of the head, the suitcase tipping. A cut on a still frame feels like a gap.

## Layering
- At most one element moves at a time in a given region of the frame. Exception: when they move together as one group.
- Stable things stay stable: subtitles, the progress bar and the brand mark do not bounce.
- A camera move (speed ramp, zoom) and a graphic animation at the same moment compete for attention. Pick one.

## How we make motion (verified path)
- Graphic motion is drawn as a sequence of PNG frames (`design_kit.py` → `bin/graphic`), one short image segment per frame on a graphics track. CapCut shows it exactly as built, and `preview.py` draws it too.
- CapCut's own text and sticker animations are allowed, but they stay UNVERIFIED until they are seen in CapCut. The preview does not draw them.
- Transparent animated overlays (ProRes 4444) come later (phase A4), after we have verified that CapCut keeps the alpha.

## Self-check questions
- If this motion were removed, would the viewer lose information or feeling? If not, remove it.
- Where is the eye at this second, and does the motion lead it there or pull it away?
- Does the moment that matters most also have the most distinctive timing?
