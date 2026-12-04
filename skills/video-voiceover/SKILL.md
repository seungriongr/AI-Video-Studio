---
name: video-voiceover
description: Voice-first narration for the video-director skill — writes the narration script and timeline, prepares the clip list for a TTS tool (Vrew by default, any tool that exports audio works), then fits the REAL voice audio onto the CapCut timeline (voice_fit). CapCut stays the only editing/export platform. Use when the user asks for voice-over, narration, 配音, 旁白, Vrew, or as step 6b of every video-director production.
---

# Video voice-over (voice first, CapCut last)

**script + timeline → TTS tool makes the voice AUDIO only → `voice_fit.py` measures it and places it on the CapCut
timeline → subtitles retimed to the real voice → the user reviews and exports ONE MP4 from CapCut.**
Never finish the video in the TTS tool; never burn its subtitles into the video.
`S` = the video-director skill folder; project `P` = `<workspace>/Projects/<YYYY-MM-DD_place>`.

## Rules
1. Narration says only what the footage/captions show; the TTS tool may not reword facts. Keep sign names as written.
   voice_fit warns when the tool's SRT differs from the script → check it.
2. Speech must fit the video (≤ max_seconds) — never speed a voice up to fit; shorten the line and regenerate it.
3. Use the user's own TTS account; never sign in for them, never buy credits.
4. New TTS projects only, named like the draft + `_voice`. Never touch existing projects.
5. Voice name and speed come from the brand profile (`brand.json` → `voice`; default speed ≈ 1.1×, brisk).

## Step 1 — Script and planned timeline (automated, tested)
`$P/voice/<stem>.narration.json`: `{"lang": "zh-TW", "lines": [{"shots": [0, 1], "text": "…", "lead": 0.2}]}`
`python3 -I $S/scripts/voice_script.py <spec> <narration.json> $P/voice/<stem>` → `.txt` (one clip per line, paste into
the TTS tool), `.json` (planned windows), `.srt`. Speaking-rate defaults: zh 6.5 chars/s, ja 8.5, en 3.0 words/s.
`python3 -I scripts/vrew_sheet.py $P/voice/<stem> "<voice>"` → `.vrew_sheet.md` (clip list).

## Step 2 — TTS: voice audio only (Vrew + Computer use: tested on one real project; manual path always works)
With Claude **Computer use** (Accessibility + Screen Recording granted, Vrew approved): follow the verified click path
in `docs/VREW_AUTOMATION.md` (new project "AI 목소리로 시작하기" → AI 목소리 panel → voice → whole narration as one
line → 목소리 사용 → export WAV + SRT). Supervised: screenshot before every click, stop on sign-in/credit prompts.
Without it: hand over `.txt` + `.vrew_sheet.md`; the user exports audio (wav/mp3; if only MP4, export MP4 —
voice_fit extracts the audio) + SRT → `$P/voice/<stem>.vrew.wav` (+ `.vrew.srt`).
Then re-cut the tool's SRT to one cue per row (tools join/split clips):
`python3 -I $S/scripts/srt_split.py $P/voice/<stem>.vrew.srt $P/voice/<stem>.json <audio> $P/voice/<stem>.vrew.rows.srt`.

## Step 3 — Fit the real voice (automated, tested with macOS voices)
`python3 -I $S/scripts/voice_fit.py <spec> $P/voice/<stem>.json <voice file> $P/work/<stem>.voice.json [--srt <srt>]`
measures the audio (`bin/audio_probe`), matches phrases to lines (text length + pauses, or SRT), places each line at its
shot, retimes subtitles (one per clip), sets the mix (footage muted, music ≤ 0.25, voice 1.0) and writes `.fit.md`.
FAIL = too long for the video / a line after its shot / phrase-count mismatch → shorten lines or pass --srt (the
re-cut `.rows.srt`). TTS exports that peak above -1 dBFS (Vrew ≈ +1): set `voice.volume` 0.8 in the fitted spec.

## Step 4 — Build, check, review (video-director steps 7–11)
QA checks every spoken phrase is on the timeline, edits fall in pauses, subtitles start with each line (±0.3 s) and stay
until it ends, voice level (peak ≤ -1 dBFS, voiced RMS -24…-10), footage/music volumes, music licence (only files in
`<workspace>/Brand/` count as licensed).

## Automation status
Automated + tested: steps 1, 3, 4 (unit + synthetic e2e, incl. the tool-SRT path) and on real Vrew voices in three
languages (one project). Step 2 with Vrew: Computer-use click path tested once (Vrew 5.0.0); not covered by automated
tests, speed slider not controllable. Without Computer use, step 2 is manual and Claude never claims the voice was made.
