# Spec format (build.py)

```jsonc
{
  "sources": [{"path": "/abs/Input/x.mov", "durationUs": 214633333, "width": 1080, "height": 1906}], // from probe_media
  "max_sec": 35,                         // cap; default 35, a format that needs more sets it (at most 180)
  "font": "/Applications/CapCut.app/Contents/Resources/Font/SystemFont/zh-hant.ttf",
  "highlight": "#FFC700",                // keyword colour (brand yellow)
  "stroke": {"color": "#000000", "width": 0.08},  // text outline (verified readable on street footage)
  "keywords": ["9號出口", "POP MART"],    // auto-highlighted in every text unless the text sets "hl"
  "shots": [{"src": 52.5, "dur": 2.5, "speed": 1.4, "file": 0, "volume": 0,
             "transition": "<name from scan_library>", "transition_sec": 0.4}],
  "texts": [{"shot": 2 | "shots": [3, 6] | "at": 1.0, "dur": 2.0,
             "text": "左轉", "x": 0, "y": 0.6, "scale": 0.76, "align": "center|left|right",
             "color": "#FFFFFF", "hl": ["…"], "hl_color": "#FFC700", "layer": 0,
             "fx": "复古黄色立体字体", "fx_native": true}],
  "arrow": {"name": "Emphasis EN Upward Arrow", "native": "up|left", "anim": "anim:sticker_animation:loop", "scale": 1.0},
  "arrows": [{"shot": 6, "dir": "up|left|right", "x": 0, "y": -0.25}],
  "stickers": [{"name": "…", "shot": 12, "x": 0, "y": 0.55, "scale": 0.8, "rotation": 0, "anim": "…"}],
  "music": {"path": "/abs/Brand/bgm.mp3", "durationUs": 123000000, "start": 0, "volume": 0.6},
  "sfx": {"path": "/abs/sfx/ui_sheet.wav", "durationUs": 3000000, "volume": 0.3, "licence": "original",
          "hits": [{"at": 4.2, "src": 0.0, "dur": 0.12, "name": "pop"}]}
}
```

- `dur` = seconds on the timeline. Source used = `dur × speed`; must stay inside the file (build checks).
- Times for texts/arrows/stickers: `shot` (one shot), `shots` [a, b] (span), or `at` + `dur` (seconds).
- Coordinates: x, y in −1…1 of the canvas, **y positive = up**. Nav captions y 0.6, step labels/checklist 0.74–0.8,
  big action words 0.3, arrows −0.25 (−0.3 under big words), hooks 0.0.
- Text scale: hook 0.8–0.9, nav 0.7–0.76, big words 1.1–1.2, checklist 0.45, step label 0.5, route card 0.55.
  Lines longer than ~20 Latin / ~12 CJK characters → add `\n`.
- `fx` = text effect (花字) by name; `fx_native: true` keeps the effect's own colours (no highlight).
  Without `fx` the reference style effect "078" stays and colours/highlight apply.
- Arrow rotation: native-up stickers up 0 / right 90 / left −90; native-left stickers left 0 / up 90 / right 180
  (CapCut rotation is clockwise); native-right: right 0 / up −90 / left 180.
  Native direction of library arrows (checked from cache images): up = Static-Collage EN Arrow Mark, Emphasis EN Upward Arrow,
  Pixelated Up Arrow, up arrow pointer ID, RGB Arrow (3 arrows); right = Emphasis EN Red Arrow 3d, Arrow Function Element-18
  (dark navy, low contrast on streets); left = Collage Arrows EN - Left Arrow; diagonal/unsuitable = arrow yes. Verified with "Static-Collage EN Arrow Mark" (native up).
- Video scale is computed to cover 1080×1920 (no black bars) from the source size.
- Fonts (CapCut built-in, always present): EN `…/SystemFont/en.ttf` (Metropolis), zh-TW `zh-hant.ttf`,
  JA `ja.ttf`, KO `ko.ttf`. Symbols like → ✓ ① are not in en.ttf but CapCut falls back to a system font
  (→ verified visible); emoji untested — avoid in key info.

## Shot-level fields (optional, read by `shots.py`)
`shots[].id` stable name for notes and diffs; `beat` (e.g. pain / route / arrival / service / relief); `intent` what the
shot must do for the viewer; `design` why it looks the way it does. They never change the build; `diff` ignores them.

## Text sizing on the canvas (calibrated)
CJK glyph ≈ 15 × 6.3 × scale px wide on 1080 (scale 0.56 → 53 px, 1.1 → 104 px). Latin ≈ 0.6 of that per letter.
Lines wrap at 82 % of the width. Instagram UI covers the bottom 20 % and a right column (lower half): keep text y > −0.6.
Glyph arrows (text "←"/"→" + 花字) count as arrows in qa.py only when the text is just the glyph.

## V3 preflight
Run `python3 -I scripts/validate_spec.py <spec.json> --files` (also called inside build.py). It validates required fields, finite positive time values, source bounds, shot references, overlay windows and max_sec ≤ 180 (default 35). It is not an exhaustive JSON Schema nor a resource/render check. Without `--files` it can validate portable historical examples on another OS.

## Voice and music (V3.0.1)
`voice` is written by `scripts/voice_fit.py` — do not hand-type it:
```json
"voice": {"path": "/abs/voice.m4a", "durationUs": 27073000, "volume": 1.0,
          "segments": [{"at": 0.1, "src": 0.0, "dur": 1.48, "text": "只要轉三次彎！"}], "fit": {...}}
```
One audio material, one segment per script line on an audio track named `voice` (each line movable in CapCut).
`at` = timeline start, `src` = start inside the voice file, `dur` = real spoken length (never stretched).
`music` {path, durationUs, start, volume} goes on its own track `music`; under a voice validate_spec requires
volume ≤ 0.35 (voice_fit sets ≤ 0.25). Shots under a voice: volume 0 (≤ 0.15 with --keep-ambience).
Audio template: harvested from a real CapCut draft if any has audio, else `references/audio_template_constructed.json`
(build prints `audio template=constructed-UNVERIFIED`).
