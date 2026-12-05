# Changelog
Format: [Keep a Changelog](https://keepachangelog.com/), versions: [SemVer](https://semver.org/).

## [Unreleased]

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
