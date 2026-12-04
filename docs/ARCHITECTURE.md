# Architecture

```
skills/video-director/
  SKILL.md                  the director's procedure (Claude reads it)
  references/*.md           judgement: director, review, graphic-design, negative-space, effects-palette, localization, styles/ …
  scripts/
    studio_config.py        the only place that knows paths/brand (config + profile)
    validate_spec.py        spec preflight (no media needed)
    build.py                spec → CapCut draft (clones from the base draft; tracks per element)
    check.py                draft structure check
    qa.py + qa_render.swift storyboard + layout/composition/arrow/pacing/audio/space checks (Vision, AVFoundation)
    space.py, space_fill.py negative-space analysis + informative fill
    auto_layout.py          composition fixer (faces, signs, focus, UI zones, semantics, balance)
    design_kit.py + graphic.swift   graphic components → transparent PNG layers
    voice_script.py, voice_fit.py + audio_probe.swift   narration timeline, real-voice fitting
    srt_split.py                                     TTS-tool SRT -> one cue per script row (pause-snapped)
    analyze_reference.py + ref_scan.swift, analyze_video/pan_track/frames_sheet/probe_media.swift   analysis tools
    index_library.py, scan_library.py   what CapCut resources exist on this Mac
    make_base.py, install_draft.sh, stage_media.py   base draft, safe install, sandbox media staging
    regress.py, make_test_media.swift   regression, synthetic footage
skills/video-voiceover/     narration + TTS hand-off (vrew_sheet.py)
```
Design rules: Claude decides, scripts execute; specs are data (JSON) per video; every element its own track; never edit
existing CapCut projects; QA states what it cannot verify. CapCut 9.x draft facts: `references/capcut-format.md`.
