# Changelog
Format: [Keep a Changelog](https://keepachangelog.com/), versions: [SemVer](https://semver.org/).

## [Unreleased]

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
