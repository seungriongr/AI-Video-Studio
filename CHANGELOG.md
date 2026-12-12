# Changelog
Format: [Keep a Changelog](https://keepachangelog.com/), versions: [SemVer](https://semver.org/).

## [Unreleased]
### Approved reference and finish quality
- Preserve the Anguk visual family and explicitly user-approved DDM.tw.mov reference through portable text-only style notes.
- Add evidence-based composition, multilingual typography, rhythm, sound and action acceptance; concrete craft defects can block approval despite technical QA.
- Follow useful content and natural narration instead of padding to twenty seconds; keep promotion measurement distinct from proven sales outcomes.
- Reference media, contact sheets, private project paths and account data remain local.
### Dongdaemun regional regression fixes
- Separate observed Naver labels from OSM geometry; reject material disagreements before rendering.
- Preserve official storage-hour comparisons across stations and reserve subtitle space.
- Add verified hotel/mall/attraction secondary map labels with source hashes and crowded-label reporting.
- Align merged Vrew cues with exported word clocks and decoded pauses; validate source hashes and measured source spans.
- Add portable regional-feature regression tests; no private pilot data/media included.
### Regional evidence / Codex upgrade
- Optional `install.sh --codex` soft links; keep existing skill folders and unrelated links, including Claude installations.
- `area_pipeline.py` / `area_context.py`: current official/Naver evidence, delivery-versus-storage checks, explicit shop business hours distinct from delivery deadlines, project-scoped official-photo provenance and file hashes.
- Multi-station context, honest estimate reporting, full-storefront photo placement, measured per-language narration, audio preflight and optional reviewed caption deduplication/word-preserving line breaks.
- Native app export remains separate; installer refuses unknown as well as running CapCut state and never quits the app.
- Portable synthetic evidence/photo/voice/link regressions; fake-folder e2e also verifies the running/unknown process guards. No private pilot data or media shipped.

### Fixed
- `area_guide` source length was truncated (`int(32.19e6)` = 32189999 µs) so the last shot failed preflight.
- `voice_timing` drops a subtitle that nearly repeats a fixed title shown at the same time ("and" vs "&").
- `voice_fit`: a designed title (`layout: fixed`) with the same words as the first voice line was taken as the
  subtitle style, so every subtitle landed on the title position; fixed texts are now never matched to voice rows.
- `qa` "subtitle leaves before the voice ends" now follows the chain of subtitles inside one voice clip.

### Added
- Store Asset Library (`asset_library.py` + `bin/image_scan`): a persistent, incremental, rights-aware image library
  for every branch — size, sharpness, Vision OCR and labels, face count, type classes, quality, dHash duplicates,
  source URL and fetch time per file, keyframes from owned footage, an all-branch `overview.html` and a `missing.md`
  gap list. `store_visuals.pick` reads it directly and never picks duplicates or frames with faces.
- Sound effects: `sfx.py` (original synthesized UI sheet + licence manifest), spec `sfx` → its own audio track,
  QA level + licence checks; Mode B places pops/ticks/whoosh/chime from the timeline (`area.json "sound"`).
- Mode B: dark map themes (light text with stroke/shadow on dark styles), branded name plate over arrival footage,
  "all close at the same time" chooser wording, English exit labels and sentence splitting.
- `area_guide.py`: one data-driven Mode B generator for every area (area.json + a brand area pack), with an evidence
  table, street-level ranges for inferred coordinates, per-step timing log, and a one-command chain from facts to
  QA. Example config and pack in `references/examples/`. Validated on a second area with no new code.
  Review-driven generic rules: cover title in ink on a brand plate with a "nearest spot" promise, named cover pins,
  a halo on street-level positions, sentence subtitles with one balanced line break (clear of the IG buttons), no
  subtitles over the end card, larger chooser, provenance rows for address/partner/price; QA step timed too.
- Voice-driven timing for free-length formats (`voice_timing.py`, Mode B chain in `references/modes.md`):
  section lengths come from the real TTS take; measured rows become voice_fit's plan (short rows merged);
  `--place` lays the voice as one continuous clip per line at its true time and styles subtitles from the spec's
  `subtitle_style` (per-time-window colours), drops a subtitle that repeats a fixed title, bridges short pauses.
- Two independent production modes (`references/modes.md`): Mode A Route Guide (one branch, real footage, the existing
  flow) and Mode B Area Discovery (an area or a city as an editorial guide: cover, area at a glance, branch profiles,
  a data-derived "which one is for you", save + book), sharing facts, geo, maps, store visuals and QA, each with its
  own quality bar. `area-guide.md` is now the shared foundation.
- Precision Review Studio (`review_studio.py`, `references/review-studio.md`), optional after a video is finished:
  - a local page with ~2 s looping review segments that snap to real cuts;
  - a range player with 0.1 s steps, boxes drawn on the frame with tags, notes per range (local or global, with an
    optional rule suggestion), submit all, versions and synced before/after;
  - `resolve` maps each note to shots, the texts under the boxes, live graphics and the map-render time;
  - `promote` writes candidate rules only.
- Area guides and city overviews (`references/area-guide.md`): `geo.py` (OpenStreetMap download, walking network,
  shortest real walks, exit × branch matrix), `map_scene.py` (styled street/city layers, subway lines in their own
  colours, river multipolygons, honest walking-area glow), `bin/map_render` (Swift: scene JSON → H.264 MP4 or stills;
  animated camera, route draw-on, pins, exit badges with nudges, cards, counters, photo cards that expand into a
  match cut), `bin/frame_grab` (full-resolution stills).
- Store Visual Intelligence (`store_visuals.py`): Vision OCR finds the frames where the branch's sign is readable in
  owned footage, scores sign size × sharpness × steadiness, indexes stills with source, time, rights and verification;
  only owned / partner-licensed assets are picked for publishing; no asset → map + info card.
- Shot layer (`shots.py`): optional per-shot `id`, `beat`, `intent`, `design` fields; `sheet` (shot table + JSON for a
  future visual board), `note` (time-coded feedback mapped to the shot and its source time), `diff` (which shots a
  rebuild changed; `--only` fails if anything else moved; before/after contact sheets of the changed shots).
- `references/narrative.md`: the traveller's arc (pain, promise, route, arrival, service, relief), opening types,
  information that is also design, shot-level intent, local redo — options, not a template.
- `design_kit.walk_clock` / `timer_badge`: a real-walking-time clock computed from one continuous source take (monotonic,
  pauses on replays, `only=` limits it to the route shots so a flash-forward cannot set it).
### Changed
- Duration cap: `max_sec` may be set per spec up to 180 s (default stays 35); `check.py` takes it as an argument and
  `qa.py --spec` reads it.
### Verified
- Area guide on a real district: the routes computed on the OSM network agree with the real footage (86 m in OSM,
  61 s on the filmed walk); three languages built, check OK, QA 0 FAIL; independent review → v2 fixed hook, dead
  camera moves, glow legibility, exit overlaps and the end card.
- Local redo on a real project: a walking clock added to 7 route shots; `shots.py diff --only` confirmed the other 9
  shots are unchanged; check OK, QA 0 FAIL; before/after sheets reviewed by eye.

## [3.5.0] — 2026-12-06 — quality first: motion previews, blind comparison, aesthetic critique (phase A1)
### Added
- `preview.py` + `bin/preview_render`: a motion preview MP4 of a built draft (footage with speed, designed graphic
  layers incl. frame-by-frame motion, texts with the real font and the calibrated size model, every audio track at its
  volume). An approximation, labelled on every frame; 花字 looks, CapCut animations and transitions are not drawn.
  `--strip` writes one frame per second.
- `bench.py`: blind old-vs-new comparison of two drafts of the same footage (X/Y shuffled, key sealed, reviewer brief
  with no names or versions). An aesthetic upgrade counts only when the blind review and the user prefer the new cut.
- `references/critique.md`: the aesthetic and creative review after technical QA (six named failures: bland,
  monotonous, cheap, templated, over-decorated, emotionless; signs of machine-made video; every finding needs a better
  solution; three changes that raise the cut most). `references/motion.md`: motion language (timing, easing, reading
  time, rhythm, layering, self-check questions). Both are principles, not FAIL rules.
- review.md: an aesthetic/creative gate; director.md: key moments explored as rendered alternatives; learning.md:
  taste rules keep id + principle + the user's words + a self-check question.
### Changed
- `voice_fit.py --keep-ambience`: footage sound is capped at 0.15 only in shots the voice plays over, and at 0.5
  elsewhere (rain, steps, a real thud carry mood). Before, every shot was capped at 0.15.
- `qa.py`: "footage sound under voice" measures only clips under the voice; a new check reports footage sound
  between lines (≤ 0.5).
### Verified
- A real route project (rainy day, zh-TW): an independent critique of the installed v1 (hook 2, rhythm 2, emotion 2) led to
  v2; a blind reviewer preferred v2 clearly (hook/rhythm/emotion/distinctiveness 2 → 4, clarity 5 → 4); its
  regressions were fixed in v3. **The user's blind verdict preferred the original v1 over v3**, so the rebuilt cut is
  not an improvement and the critique method is not yet calibrated to the user's taste. The tools work as intended (they
  made that verdict possible); the critique's conclusions must not be promoted to rules. Regression 12 specs, 0
  regressions; e2e OK.

## [3.4.0] — 2026-12-05 — production state (phase 1 of the roadmap)
### Added
- `studio.py`: project state **derived from files on disk** (specs, voice files, drafts, QA reports, installed drafts),
  so it is always true and works for projects made before it existed. `status` (newest version per language+concept,
  `--all` for every one), `next` (the next step of every unfinished version with its command), `resume` (status + next
  + open questions + cost). QA counts only when the newest draft of a version was checked.
- Cost log in `<project>/project.json`: `studio.py log <P> minutes|rebuild|tts_credits|intervention <n> [note]`, plus
  open questions for the user (`open` / `close`).
- Footage analysis cache keyed by the footage's SHA-1 (`studio.py analyse`): the same footage is analysed once, even
  across projects; a project's own analysis files are never overwritten.
- Draft cleanup in two steps: `studio.py clean --plan NAME|GLOB…` writes a plan (refuses the base draft and drafts
  this tool did not make; nothing moves), `clean --apply <plan>` moves exactly those drafts to `<scratch>/trash/<stamp>/`.
  Nothing is deleted and CapCut's own folder is never touched.
- Unit tests (6) and an e2e step for all of the above.
### Changed
- Docs: a private brand profile can live outside the repo; migrating an existing studio onto the repo scripts is
  described in `docs/CONFIG.md` (verified on the maintainer's studio: two real projects rebuild identically).

## [3.3.1] — 2026-12-05 — voice alignment fixes from a second real project
### Fixed
- `srt_split.py`: one audio pause could be given to two rows (a zero-length row), and a boundary could snap to a pause
  past the next row's position (a negative-length row). A boundary now lies after the previous one and before the next
  row's character estimate. Unit tests that fail on 3.3.0.
- `voice_fit.py`: script rows were matched to the first spec text with the same words, so a progress label equal to a
  voice line ("Exit 3") became a subtitle and moved (QA overlap FAIL). Subtitles (layer 0) are matched first; the
  matching is now the pure function `match_texts` with a unit test.
### Changed
- Vrew click path also verified on Vrew 5.0.1 (second real project, three languages).

## [3.3.0] — 2026-12-04 — Vrew voice via Computer use, real-voice three-language fitting
### Added
- `docs/VREW_AUTOMATION.md`: macOS permissions, the Vrew 5.0.0 click path Claude runs with Computer use (new AI-voice
  project → voice → whole narration → 목소리 사용 → export WAV + SRT), recovery table, manual fallback.
  Status **Tested (1 real project, 3 languages)**, supervised; not covered by automated tests.
- `srt_split.py`: re-cuts a TTS tool's SRT (one cue per tool clip) to one cue per script row, snapping boundaries to
  audio pauses; refuses reworded text. Unit tests + an e2e step that runs the tool-SRT path through `voice_fit --srt`.
- Multilingual layout and social safe-area guidance (`graphic-design.md` §4): right-edge groups clear of the IG
  right-button column, per-language right edge, fixed groups, two-line long subtitles.
### Fixed
- `design_kit.text_w`: Latin capitals/digits 0.66 em, lowercase 0.5 em (was one 0.55 factor): all-caps labels no
  longer collide with the next label. Unit tests.
### Changed
- Capability matrix, workflow, voice-over skill and the three READMEs describe the Computer-use voice step and what is
  still unverified (speed slider, other Vrew versions, voice playback inside CapCut).
- Documented: Vrew WAV exports peak ≈ +1 dBFS → `voice.volume` 0.8; holding an end card for a long real voice within
  the length cap (same source span, lower speed).

## [3.2.0] — first public release candidate
### Added
- Negative Space Intelligence: detail + attention grids, natural vs dead space, density curve, informative space fill.
- Graphic layers: design kit components (info card, progress bar, arrow badges, brand end card, route-trail motion).
- Rule tiers L1/L2/L3 with design overrides (`why`, `design_overrides`).
- Voice-first workflow: narration timeline, TTS clip sheet, real-voice fitting, audio QA.
- Composition QA (faces, signs, attention) and auto-layout with semantic anchors.
- Config + brand profiles, `install.sh`, `doctor.sh`, synthetic test footage and base, e2e test, CI.
### Fixed
- Texts inherited the base draft's text effect (all subtitles rendered with it); QA now reads effects inside styles.
- CapCut sandbox: media staged into a folder inside ~/Movies on install.
- Audio reading of non-contiguous buffers (AIFF), overlapping text segments on one track, QA analysing under graphics.

## Earlier (private development, 2026-11)
V1 spec-driven builder and safe installer → V2 style library, reference analysis, visual QA, regression →
V3 creative director contract, voice-first, graphic design, negative space.
