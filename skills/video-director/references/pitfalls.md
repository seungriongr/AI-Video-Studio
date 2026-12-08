# Problems already solved — do not repeat

| Problem | Cause | Fix (already in the scripts) |
|---|---|---|
| Material length = clip length, size 1920×1080 | capcut-mcp `add_video` without ffprobe (not installed; /usr/local/bin not writable) | `probe_media` (AVFoundation) gives real values; `build.py` writes them. Don't use MCP add_video for new footage. |
| `raw_patch` wipes arrays | MCP raw_patch replaces arrays wholesale | Use `build.py`, never raw_patch for materials/tracks |
| capcut-mcp syntax error after patching | a `//` comment inside a one-line function | use `/* */` in one-line JS |
| Duplicate material id 3982E7C4… | inherited from CapCut's own original draft | `build.py` drops unused materials; `the first test draft` itself still has it (harmless, historical) |
| `capcut_validate` reports overlaps that are not in the file | MCP caches drafts in memory | `capcut_discard` first, or trust `check.py` |
| Overlap: decorative sticker on the arrow track | same track | stickers get their own track (`xtrack`) |
| New draft not visible / index overwritten | copied while CapCut was running | `install_draft.sh` refuses while CapCut runs; ask the user, then normal quit |
| User "closed" CapCut but it kept running | red button closes the window only | check `pgrep -x CapCut`; ask for ⌘Q or quit via osascript with OK |
| User tried to import the draft as media | import dialog ≠ draft list | tell them: home screen → project list → double-click |
| `quit app` printed "user cancelled (-128)" | CapCut showed a save prompt | re-check with pgrep; it did quit |
| Highlight colour ignored over text effect | `use_effect_default_color: true` | builder sets false unless `fx_native` |
| Text wider than screen | scale ×1.3 on long lines | max ~0.76 for nav; split lines >20 chars |
| en.ttf lacks → ✓ ① | font coverage | CapCut falls back; → verified OK. Use zh-hant/ja fonts for CJK |
| Clips with phone "preview" repeat the route | camera app recorded a preview first | first 38 s duplicated 03:00–03:35 in one phone recording; detect repeats via contact sheets |
| Hardcoded 1906/1080 in frames_sheet | first footage size | now reads the real display size |

## Vrew (2026-11-29)
- Vrew web (vrew.ai/ko/try) refuses the Claude app's built-in browser ("Chrome 브라우저에서 접속해 주세요"). It must be driven in the user's real Chrome (Claude in Chrome extension on THIS Mac) or via the desktop app.
- Claude in Chrome file_upload is capped at 10 MB per call — a 30 s 1080×1920 export is usually larger, so upload video through the desktop app, or only use Vrew for voice from text (AI 목소리로 시작하기).
- Desktop installer ~/Downloads/Vrew-4.7.1.dmg checked: from vrew-files.voyagerx.com, app notarized (Developer ID VoyagerX, Inc. 38LJVH267X), universal, macOS 12+. Not installed yet.
- The user's usual Vrew entry is 새로 만들기 → **AI로 숏폼 만들기** (they use it often). Prefer it; feed it our narration text so facts stay verified (do not let Vrew's AI write route facts).
- Control needed: Claude in Chrome connected on THIS Mac (the 3 connected browsers on 2026-11-29 were all Windows), or Computer use turned on for the desktop app.

## V2 tools (2026-11-30)
- qa_render text size calibration: CJK glyph width = font size 15 × K 6.3 × clip scale on the 1080 canvas
  (measured on a real export vs its draft). CapCut wraps lines at `line_max_width` (0.82) — the renderer must wrap
  too, otherwise long hooks look off-canvas (false FAIL seen on EN_spotlight before the fix).
- Arrow vs pan check: arrows are often placed on the APPROACH, the real turn happens across a cut → weak/opposite pan.
  Only |pan| ≥ 60 is a FAIL; weaker = WARN → look at frames (frames_sheet) before changing anything.
- A "→" inside a checklist line is a bullet, not a direction; only a text that is just an arrow glyph counts.
- Vision OCR finds signs in the footage: titles/subtitles covering the sign the video is about are a real problem
  (clean v1 opening subtitle covered the destination sign).
- Cut detection on handheld walking footage: frame-diff baseline is high (35–50); a cut = spike > 1.4× its 4
  neighbours and > 45. Soft cuts inside long walks can be missed — check shots_sheet.jpg.
- Never `rm -rf $VAR/$VAR` (blocked by the safety check); use "${T:?}/${N:?}".
- Shell safety: shasum default is SHA-1; compare like with like (`shasum -c file`).

## V3 merge on the Mac (2026-12-01)
- V3 came from a Linux build; merged over a backup (`Backup/skills_V2_before_V3_20261201-090914`). Mac results: Swift bootstrap OK,
  portable tests 15/15, regress.py 9/9 OK (0 FAIL), Input checksum OK.
- `test_no_media_required_for_portable` assumed the footage is absent (Linux) -> now uses a fake path so it also passes on the Mac.
- voice_script.py V3 split long windows proportionally -> the long clause got >3 s and TW_countdown's last line failed.
  Now: each clause gets its speaking time, spare time is shared up to 3 s per clip, the rest is a silent tail. Test added.
- qa.py: V3 downgraded every arrow-vs-pan conflict to WARN. Kept V2's rule: |pan| ≥ 60 opposite = FAIL (Facts gate);
  weaker = WARN with mandatory route-evidence review.

## V3.0.1 voice-first (2026-12-01)
- No CapCut draft on this Mac had audio → no real template to harvest. build.py falls back to
  `audio_template_constructed.json` (BASE video-segment fields + CapCut local-audio material fields), UNVERIFIED until a
  draft built with it plays in CapCut. A real harvested template always wins.
- audio_probe / ref_scan read CMBlockBuffer via a raw pointer for the TOTAL length — wrong for non-contiguous buffers
  (AIFF gave peak +770 dB). Fixed: `CMBlockBufferCopyDataBytes`. Also float PCM must set `AVLinearPCMIsBigEndianKey: false`,
  and some headers carry no duration (inf → JSON crash) → duration from decoded samples.
- TTS pauses at commas too → more phrases than lines. voice_fit groups phrases by dynamic programming (text-length
  share + bonus for cutting at long pauses). Verified on Meijia/Kyoko/Samantha: every line within 0.4 s of its true length.
- Lines run together (no pause) → fewer phrases than lines → FAIL with "export Vrew's SRT and pass --srt".
- qa.py: a title starting at 0 s was counted as line 1's subtitle → the subtitle track is now the text track that
  best matches the voice start times.
- Never fix a too-long voice by speeding it up: voice_fit FAILs and names the lines to shorten.
- (demo run) Real TTS reads Latin sign names letter by letter (an all-caps shop name ~3.5 s) — far longer than the script estimate
  (2 units per word). voice_fit catches it; fix by giving the shot more footage, not by renaming the sign.
- voice_script now also splits at colons (：/ :) — "Turn three: right at <SHOP NAME>." had no other safe boundary.
- voice_fit splits a subtitle that spans several voice clips into one subtitle per clip (the user's Vrew layout);
  qa.py "subtitle starts with each voice line" flagged the second half otherwise.
- install_draft.sh "test path still referenced" also fires when a voice/music file lives under the scratch folder (harmless if the file exists). Keep real voices in Projects/<project>/voice/ so drafts never depend on the scratch folder.

## CapCut is sandboxed (found 2026-12-01 on the first voiced draft)
- CapCut (com.lemon.lvoverseas) has app-sandbox + assets.movies.read-write: it reads ~/Movies and files the user once
  opened in CapCut, nothing else. The voice in a project voice folder showed "미디어 분실" although the file existed; the audio
  TRACK itself was accepted (segments + 00:24 length shown). The original footage only worked because the user imported it once.
- Fix: install_draft.sh → stage_media.py APFS-clones every media file outside ~/Movies to <media_dir>/ (cp -c:
  no extra space, originals untouched) and rewrites draft_info + mirror + draft_meta_info. Also drops stale media-list
  entries inherited from the base draft (Desktop/an old clip, deleted by the user).
- Do not delete <media_dir> while drafts use it (avs_media_map.json in each draft lists its files).

## V3.0.2 composition (2026-12-01)
- Vision attention *salientObjects* on street POV footage = almost the whole frame → useless. Use the attention heat
  map (16×8 grid in render.json "heat"); mean heat under a text box > 0.45 = focal area.
- OCR `.fast` missed an angled shop sign → qa_render uses `.accurate` (13 frames, still fast enough).
- auto_layout v1 moved titles first, then chose the subtitle home around them → all subtitles jumped into the focal
  centre (looked worse). Fixed: subtitles first (designer's home + designer exceptions kept), titles/arrows second.
  Always compare storyboards by eye before keeping an auto-layout result.
- index_library listed our own voices as "music" → audio under /voice/, <media_dir>/, testvoice is skipped.
- "FF…" resources the user downloaded: not in CapCut's resource DB (ressdk_db rp.db `effect` table) nor Downloads →
  CapCut only records a resource once it is used; ask the user to apply it once in any draft.

## V3.1 graphic design (2026-12-01, from the real v5 export)
- Every text inherited the BASE text's effectStyle (078) → yellow + black outline everywhere; qa only read the fill colour
  so the storyboard showed white. build.py now drops effectStyle + the effect ref when a text has no "fx"; qa reads
  effects named inside styles.
- "ART Paper EN - Paper" is a text style, not a panel. Panels come from design_kit/graphic PNGs (overlay video tracks,
  material type photo, staged to ~/Movies by install_draft.sh).
- Two texts on one layer overlapping in time = invalid CapCut track → build.py opens sub-tracks automatically.
- qa must analyse the picture AFTER graphics (OCR found signs under an opaque end card) and must not count graphics
  as overlays or as shots (only the first video track is footage).

## V3.2 negative space (2026-12-01)
- First threshold (largest block ≥ 22 %, safe area to 1440 px) missed the shot the user pointed at → safe area to 1560 px, block ≥ 18 % or empty ≥ 28 %.
- Trail chevrons at 70 px were invisible on the storyboard → 170 px. Always look at the filled frame.
- A sed-style replace in qa.py docstring also hit a code comment → syntax error; check with ast.parse after edits.

## 3.3.0 (real Vrew voices, three languages)
- TTS SRT cue count ≠ script rows (12 / 9 / 11 vs 14) → `voice_fit --srt` refused. `srt_split.py` re-cuts per row,
  snapping inner boundaries to audio pauses (all 11 real splits snapped to a pause).
- A real voice ran 0.74 s past the video (closing line 3.04 s) → end card held longer within the length cap; holding
  it at the old speed ran past the source clip (build preflight FAIL) → same source span at a lower speed.
- English all-caps label overlapped the next label: one flat Latin width factor (0.55) → capitals 0.66 / lowercase 0.5.
- Opening group drifted into the IG right-button zone and auto_layout moved one member away from the others →
  right edge 945 px (905 px for English) + `layout: fixed` on every member.
## 3.3.1 (second real Vrew project)
- `srt_split` gave one pause to two rows (zero-length row) and snapped past the next row (negative row) → a boundary
  must lie after the previous boundary and before the next row's character estimate.
- `voice_fit` turned a progress label with the same words as a voice row into a subtitle → layer-0 subtitles are
  matched first. Still avoid labels identical to a voice line.
- `voice_script` splits a row at an abbreviation dot ("Univ."): write the abbreviation without the dot in the
  narration; `srt_split` ignores punctuation, so the TTS text still matches.
- Placing each subtitle row's audio at its SRT cue start but cutting the source at the row's first phrase shifted the
  voice early and cut inside words ("C, Main St: | Exit 9"). When sections come from the voice, use
  `voice_timing.py --place` (continuous clip per line, true time).
- With no subtitle in the spec, voice_fit fell back to a centre-screen default (y 0.5 ≈ 25 % from the top): captions
  sat on cards and the route. Give free-length specs a `subtitle_style` (caption band above the IG bottom zone).
- White subtitles on a light map / yellow end card were weak; use ink there and white + stroke only on photos
  (`subtitle_style.by_time`).
