# Precision Review Studio (optional)

Use it only when the owner wants to refine a finished video. It is never a gate in production.

```
python3 -I scripts/review_studio.py build <project> --video <preview.mp4> --spec <spec.json> --name v3 [--draft <name>]
python3 -I scripts/review_studio.py serve <project>            # http://127.0.0.1:8765 (local only)
python3 -I scripts/review_studio.py resolve <project>/review_studio/notes/latest.json
python3 -I scripts/review_studio.py promote <notes.json> <note_id> references/feedback.md   # only after the owner says yes
```

## What the page does
- **Grid of review segments.** The video is cut into review segments of about 2 s; a boundary snaps to a real cut
  when one is within 0.9 s. Hover a tile and it loops. The segments are only a way to point at a moment. They never
  change shot lengths, camera moves, audio or the story.
- **Player.** Range loop with start and end in 0.1 s steps. `[` / `]` take the playhead. The shot timeline shows
  each shot's id, beat and intent.
- **Boxes.** Draw a box on the frame to mark an object, with a tag: arrow, subtitle, title, logo, route, sign, card,
  map, colour, sound, other. Box coordinates are stored as 0..1 of the frame.
- **Notes.** Each note has a range, its boxes, free text and a scope (local or the whole video), plus an optional
  "suggest as a brand rule" flag (default off). Notes are kept in localStorage until they are submitted.
- **Submit all.** The page POSTs to `notes/notes_<version>_<time>.json` and `latest.json`. Without the server, "copy
  all" gives text + JSON to paste into the chat.
- **Versions / compare.** Every `build` adds a version to `versions.json`. "Original / Revised" plays two versions
  side by side, synced. Undo means choosing an earlier version, which is never overwritten.

## How Claude handles submitted notes
1. `resolve` maps every note to:
   - the shots it touches, with source times;
   - the editable texts whose box overlaps the drawn box;
   - the live graphics;
   - for map shots, the map-render time, because the fix belongs in the scene generator, not in the cut.
   It writes `latest.workorder.md`.
2. Fix only what the notes name: a new spec or scene, and a new draft name. Old drafts and old versions stay.
3. Prove that nothing else moved: `shots.py diff old.json new.json --only <ids>`. A map change must re-render only
   the scene layers in that time window.
4. Rebuild, then run check, qa and preview. Then `build --name <next>` adds the version, and the owner compares.
5. A note marked "whole video" or "suggest as a brand rule" is applied to this video only. It becomes a rule
   (`feedback.md` / brand) only after the owner confirms. `promote` writes a CANDIDATE line, not a rule.

## Verified (2026-12-08, Hongdae area v2c)
- Page served locally: 16 review segments, tiles loop on hover, and a box was drawn.
- Two notes were submitted and saved to `notes/`.
- `resolve` hit:
  - the right shot and the hook text for note 1;
  - the map shot at map time 5.5–6.8 s for note 2.
- Note 2 was applied as v2d: the route to A draws slower. `shots.py diff`: only #1 changed. The before/after frame at
  9.0 s shows the route still drawing.
- Compare view: the two players stayed within 0.02 s.

Not verified:
- touch drawing on a phone or tablet (the page uses pointer events);
- the audio of preview files (previews are 15 fps proxies).
