# CapCut 9.5.0 (macOS) draft facts — verified on this Mac, 2026-11-28

- Drafts: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/<name>/`. Index: `root_meta_info.json`
  (CapCut rewrites it on quit and rescans folders on launch — a new folder copied in while CapCut is closed shows up
  in the list automatically; no need to edit the index).
- Timeline file is `draft_info.json` (not `draft_content.json`), with an **identical mirror** at
  `Timelines/<draft_info.id>/draft_info.json`. Always write both.
- `draft_meta_info.json`: `draft_id`, `draft_name`, `draft_fold_path`, `draft_root_path` must match the folder.
- Times are microseconds. `segment.source_timerange.duration = target duration × speed`; speed also lives in a
  `materials.speeds` entry referenced from `extra_material_refs`.
- Clip transform x/y −1…1, y up. Rotation degrees, clockwise.
- Video material needs the real `duration` (whole file), `width`, `height` (display size). Wrong values come
  from capcut-mcp when ffprobe is missing (see pitfalls).
- Text material: `content` is JSON `{"text", "styles":[{range:[utf16 start,end], fill, font{path}, size,
  effectStyle{path,id}, strokes[]}]}`. Several styles = per-range colours. `use_effect_default_color` must be
  false for custom fill colours to show over a text effect; true keeps the 花字 colours. `alignment` 0/1/2.
- Text segment `extra_material_refs`: [material_animations (text anim slot), effects (text_effect), effects].
  Swap the `text_effect` ref + `effectStyle` to change the 花字.
- Sticker material path is in the CapCut cache (`…/Cache/artistEffect/…` or `…/Cache/effect/…`); a sticker loop
  animation = `material_animations` entry `{type: sticker_animation, animations:[{type: loop, path, resource_id}]}`
  referenced by the sticker segment.
- Effects are NOT inside the draft: only a path into the local cache. A resource never downloaded on this Mac
  cannot be used → harvest from the user's own drafts (`scan_library.py`).
- `.locked` file inside a draft = CapCut has it open.
