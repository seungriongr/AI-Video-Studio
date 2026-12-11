# Capabilities — what is automated, what is manual, what is planned

Status words: **Verified** = tested on a real Mac with CapCut 9.5 and real footage in production, and covered by tests ·
**Tested** = covered by automated tests (unit / synthetic end-to-end) but not yet confirmed in many real projects ·
**Manual** = a person must do it · **Planned** = not built yet.

## Regional evidence and Codex upgrade (unreleased)

| Capability | Status | Limit |
|---|---|---|
| Codex soft-link install (`--codex`) without replacing Claude links or unrelated destinations | Tested | Requires the host's existing native-app access for UI work |
| Official/Naver evidence gate, service-mode checks, explicit shop-hours scope, authorized photo hashes | Tested (portable synthetic regressions; private three-language regional pilots) | The agent supplies truthful live observations; the gate is not a crawler or license adjudicator |
| Multi-station comparisons and full-storefront photo cards | Tested (private two-station pilot) | Equal-number exits across stations stop; photos do not prove a real walk |
| Per-language measured narration, reading holds, optional semantic caption deduplication | Tested (real Vrew5.0.1 pilot, three languages; portable checks) | Subjective listening, actual CapCut playback and final export remain separate |
| CapCut final MP4 export for this new regional workflow | Manual / unverified in the pilot | A studio preview is not a CapCut export |

The public changes contain code and anonymous tests only; private sources/media/voices are not shipped.
See [regional-evidence.md](../skills/video-director/references/regional-evidence.md). Current-source research and TTS
are agent-orchestrated, not unattended background APIs. The remainder of this table describes earlier capabilities.

## Automated by Claude / Codex + the scripts
| Step | Status | Notes |
|---|---|---|
| Probe footage (duration, size, fps, audio) | Verified | `probe_media` (AVFoundation) |
| Footage analysis: sharpness, motion, contact sheets, camera pan, signs (OCR) | Verified | `analyze_video`, `pan_track`, `frames_sheet`; a human/Claude still looks at the sheets |
| Reference-video analysis (cuts, rhythm, on-screen text, palette, audio) | Verified | `analyze_reference.py` + `ref_scan` |
| Concept, style, script and multi-language copy | Verified | Claude, using `references/` (director, styles, localization) |
| Spec validation (timeline, ranges, ≤35 s, voice/music bounds) | Verified | `validate_spec.py`, unit tests |
| Narration timeline + TTS clip sheet | Verified | `voice_script.py`, `vrew_sheet.py` |
| Fitting the real voice to shots, subtitle retiming, mix levels | Verified | `voice_fit.py`, `audio_probe`; macOS test voices; real Vrew voices tested in 1 project (3 languages, 3.3.0) |
| Re-cutting a TTS tool's SRT to one cue per script row (pause-snapped) | Tested (1 real project, 3 languages) | `srt_split.py`; unit + e2e |
| Generating the voice in Vrew via Claude Computer use (new project, voice, export WAV + SRT) | Tested (2 real projects, Vrew 5.0.0 and 5.0.1) | supervised; `docs/VREW_AUTOMATION.md`; no automated test can drive Vrew; speed slider not controllable |
| Building an editable CapCut draft: video, subtitles, titles, text effects, arrows, stickers, graphics, voice, music — each on its own track | Verified | `build.py`; CapCut 9.5 drafts opened and played |
| Designed graphics (info card, progress bar, arrow badges, brand end card, route-trail motion) | Verified (looks confirmed in CapCut by the maintainer) | `design_kit.py` + `graphic` |
| Motion preview MP4 of a draft (picture, graphic motion, texts, sound) for watching and comparing | Tested (1 real project, 4 versions) | `preview.py` + `preview_render`; approximation: 花字, CapCut animations and transitions not drawn |
| Blind old-vs-new comparison + independent aesthetic critique | Tested (1 real project: AI reviewers preferred the rebuild, the user's blind verdict preferred the original — not yet calibrated) | `bench.py`, `references/critique.md`; the user's verdict decides |
| Shot layer: per-shot intent, time-coded notes, shot-level diff + before/after for local redos | Tested (1 real project, 1 local redo) | `shots.py`, `references/narrative.md`; reserved JSON for a visual board, no UI |
| Real-walking-time clock from a continuous take | Tested (1 real project) | `design_kit.walk_clock` / `timer_badge`; true only if the walk is one take |
| Animated area / city maps from OpenStreetMap: walking routes, exits, walking area, branch cards, camera flights | Tested (1 district guide × 3 languages, 1 city overview × 3 languages) | `geo.py`, `map_scene.py`, `bin/map_render`; routes need one real-walk check per area |
| Storefront stills from owned footage by sign OCR, with a rights-aware index | Tested (2 storefronts, 2 clips) | `store_visuals.py`; map-platform photos are reference only, never embedded |
| Mode B Area Discovery (editorial area guide: cover, branch profiles, data-derived chooser) | Tested (2 areas × 3 languages, real TTS, built + QA; the second area made by the generic `area_guide.py` with no area code) | `references/modes.md`; CapCut export not automatic; studio preview is an approximation |
| Voice-driven section timing for free-length videos (`voice_timing.py`: sections from the real voice, continuous placement, subtitle style) | Tested (3 languages, real TTS takes, build + check + qa) | Hearing the mix still needs a person; CapCut audio template stays UNVERIFIED until played once |
| Precision Review Studio (looping review segments, boxes, notes, resolve, versions, compare) | Tested (local page, 2 notes → fix → new version) | `review_studio.py`; optional, never a gate; phone touch not tested |
| Multilingual layout: per-language text widths (CJK / Latin capitals / lowercase), right-edge groups clear of IG buttons, fixed groups | Tested (1 real 3-language project) | `design_kit.text_w`, `references/graphic-design.md` §4; unit tests |
| Structure check | Verified | `check.py` |
| Visual QA with storyboard: layout, faces, signs, attention, overlaps, IG UI zones, arrow vs camera pan, reading time, pacing, loop seam | Verified | `qa.py` + `qa_render` (Vision); approximate render, see "cannot" below |
| Audio QA: completeness, edits in pauses, subtitle sync, levels, licence | Verified | `qa.py` section 6 |
| Voice track playing inside CapCut (constructed audio template) | Verified on the maintainer's Mac (CapCut 9.5, 2026-12-01); per machine until you listen once | open one voiced draft and listen; record it in your profile's `verified.json` |
| Composition auto-layout | Tested | `auto_layout.py` (always compare storyboards by eye) |
| Negative-space analysis and informative space fill | Tested (one real project + e2e) | `space.py`, `space_fill.py` |
| Safe install into CapCut (new folder, snapshot proves nothing else changed; media staged for the sandbox) | Verified | `install_draft.sh`, `stage_media.py` |
| Feedback routing and rule tiers (L1/L2/L3) | Verified | profile `feedback.md`, `effects-palette.md` |
| Regression of your own specs | Verified | `regress.py` (+ golden) |
| Project state, next step, resume after a break (derived from files) | Tested (2 real projects + e2e) | `studio.py status / next / resume` |
| Cost log (minutes, rebuilds, TTS credits, interventions) and open questions | Tested (unit + e2e) | `studio.py log / open`; entries are written by Claude or you, not measured |
| Footage-analysis cache by footage hash | Tested (1 real footage: 8.2 s → 0.4 s, identical files) | `studio.py analyse` |
| Draft cleanup (plan, then move to a trash folder; never deletes) | Tested (unit + e2e + 1 real scratch folder) | `studio.py clean` |

## Manual (a person does it)
| Step | Why |
|---|---|
| Shooting footage, stating the goal | — |
| Confirming route/place facts that the footage does not show, and service facts (hours, prices) | the tools never invent facts |
| Making the base draft once in CapCut (2 clips, 2 texts, 1 sticker) | it must come from your own CapCut version |
| Generating the voice in the TTS app — when Computer use is off, or for other TTS apps | no TTS API is used; with Computer use on, Claude can run Vrew (tested once, above) |
| Signing in to the TTS app, buying credits | never done by Claude |
| Quitting CapCut before an install (Claude asks each time) | CapCut rewrites its index on quit |
| Reviewing in CapCut and **exporting the final MP4** | CapCut has no export API |
| Choosing/adding licensed music and a logo (`Brand/`) | licences |
| Publishing | always a human decision |

## Cannot be checked automatically (reported as UNVERIFIED)
The exact look of CapCut text effects, animations, transitions, sticker sizes, text shadows/background plates, and the
final mix by ear. Compare a real export (`analyze_reference.py` on the MP4 + frames) — the maintainer found a real bug
this way (an inherited text effect), now fixed and covered.

## Planned
- Vrew via Computer use on more projects/versions → status Verified; speed slider control.
- Music selection from a licensed library in `Brand/` with beat-aware cuts.
- More styles built on real footage (viral story, cinematic brand), more languages.
- Logo support in the brand end card (PNG from the profile).
- CapCut export automation if CapCut ever offers an API.
- Windows support (CapCut Windows draft paths) — not started.

## Bottom line
Put footage in `Input/`, ask Claude: you get an **editable CapCut draft** with cuts, subtitles, graphics, text effects,
arrows, and (after you generate the voice in your TTS app) the fitted voice-over and music on separate tracks.
**The final MP4 export is manual.** Voice generation in Vrew can run through Computer use (tested once, supervised); otherwise it is manual.
