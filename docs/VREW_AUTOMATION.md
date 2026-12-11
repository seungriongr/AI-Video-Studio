# Vrew voice generation with Claude Computer use (3.3.0)

Status: **Tested on two real projects** (macOS 26, Vrew 5.0.0 and 5.0.1, three languages zh-TW / ja / en, voice 애덤
"Adam", Eleven v4). The click path works with Claude's *background* Computer-use tools, which don't take over your
screen. No automated test can drive Vrew, so treat every run as supervised. The manual path below always works.

Vrew only makes the **voice audio** (+ its SRT). CapCut stays the only editing and export tool.

## Codex and current host tools
The workflow also ran through Codex native computer use on Vrew5.0.1 for a three-language regional-guide pilot.
This is a supervised, version-specific observation, not an unattended guarantee. Inspect the host's current API,
app state, quota and price before generation; existing permissions/account do not authorize new permissions or a purchase.
Use the user's already selected voice unless changing it is authorized. Keep all voice projects and exports newly named.
A source-SRT match verifies words, not subjective pronunciation or final mix quality. See
[regional-evidence.md](../skills/video-director/references/regional-evidence.md) for measured maps, caption space and export boundaries.

## 1. One-time setup (manual, only when the user requests it)
Do not change these macOS permissions automatically; if current access is unavailable, prepare the script and use the manual audio handoff.
1. Claude desktop app → Settings → **Computer use** → on (background control is enough).
2. macOS System Settings → Privacy & Security → grant the **Claude** app **Accessibility** and **Screen Recording**
   (Computer use cannot see or click any app without both; restart Claude after granting).
3. The first time Claude asks to control Vrew, approve it in the access dialog. Ask for the app by its bundle id
   `com.voyagerx.vrew` if the name lookup fails (the dialog may show an older version string; that is harmless).
4. Sign in to Vrew yourself. Claude never signs in, never buys credits and never changes account settings.
   Cost reference: 1 credit per 100 characters of text (Vrew 5.0.0).

## 2. Click path (per language, verified)
| # | Action in Vrew 5.0.0 | Notes |
|---|---|---|
| 1 | 파일 (File) → 새로 만들기 (New) → **AI 목소리로 시작하기** (Start with AI voice) | If Vrew asks to save the open project, save it: name it after the draft + `_voice`. An empty project opens with one empty clip. |
| 2 | Tab **AI 목소리** → button **AI 목소리** → panel → **최근 사용** (recent) → voice row | The voice name comes from `brand.json → voice`. |
| 3 | Click the panel's text box, then set the **whole narration as one line**: the `.txt` lines joined with their sentence punctuation | Typing multi-line text in the background jumbles it, so replace the field's whole value in one go. |
| 4 | **목소리 사용** (Use voice) | Vrew inserts the clips **after the selected clip**, split at punctuation. Delete the leftover empty clip 1 with its ✕. |
| 5 | 내보내기 (Export) → **오디오 파일 (mp3, wav)** → all scenes, **WAV** → 내보내기 → save sheet: file name `<stem>.vrew.wav` → 저장 | Saves to Documents by default; move into `<project>/voice/`. |
| 6 | 내보내기 → **자막 파일 (srt)** → 내보내기 → `<stem>.vrew.srt` → 저장 | Same folder. |

Speed: the speed slider could not be set reliably from the background, so the default speed (0) was used. If your
profile asks for a faster voice, set the slider yourself before step 4.

## 3. After Vrew: SRT re-cut, fit, levels (automated, tested)
- Vrew's SRT has one cue per **Vrew clip**, not per script row: it joins lines read without a pause and splits at
  punctuation (real run: 12, 9 and 11 cues for 14 script rows). `voice_fit.py --srt` needs one cue per row, so:
  `python3 -I $S/scripts/srt_split.py <stem>.vrew.srt <stem>.json <stem>.vrew.wav <stem>.vrew.rows.srt`.
  The script maps rows onto the SRT text and snaps each boundary inside a cue to the nearest real pause in the audio.
  It stops if the words differ, because the TTS tool must not reword facts.
- `python3 -I $S/scripts/voice_fit.py <spec> <stem>.json <stem>.vrew.wav <out.json> --srt <stem>.vrew.rows.srt`
  places each line at its shot with its **real length**; the voice is never sped up.
- Vrew float WAV exports can measure above0dBFS in the native probe. `voice_fit.auto_gain` measures the take and sets gain toward −16dBFS voiced RMS with a −1.5dBFS peak ceiling, never boosting above1.0. QA judges the mixed level; there is no fixed0.8 floor.
- If a native decoder reports −120dB/no segments despite a valid WAV, stop and independently decode the file; inspect execution context instead of accepting a silent take or changing OS permissions.
- If an SRT cue spans two branch descriptions, inspect any character-estimated boundary against a real pause or exported word timing before using it as a scene cut.
- QA "voice cut point inside a word" can be a sub-0.1 s pause or an exact Vrew clip boundary. Check with
  `bin/audio_probe <wav> --min-gap 0.03 --thr -30` before regenerating anything.

## 4. When it fails — recovery
| Symptom | Recovery |
|---|---|
| Computer use cannot see/click Vrew | Check both macOS permissions (section 1), restart Claude, request access by bundle id. |
| The clip's inline 확인 (confirm) button ignores scripted text | Use the AI 목소리 **panel** (step 2–4) instead of the inline clip box. |
| Text arrives jumbled or partly typed | Replace the field's whole value with one line; never type line by line in the background. |
| Clips inserted in the wrong order | They go after the selected clip: select the right clip first, or cut and paste the clip after clip N; delete empty clips. |
| A click lands on the wrong control after a dialog | Take a fresh screenshot before every click; layouts shift when panels open or close. |
| "Save the current project?" prompt | Save it under a `_voice` name; never discard a project you didn't create. |
| 저장 (Save) refused in the save sheet | Expand the sheet with its disclosure triangle, then press Save. |
| Not enough credits / sign-in requested | Stop and tell the user. Never buy credits, never sign in. |
| Generation seems stuck | Wait and re-screenshot; check the clip list before generating again, because a retry spends credits a second time. |
| `srt_split.py` FAIL "SRT text differs" | Vrew changed a word; fix that clip's text in Vrew (to the script wording), regenerate that clip, export again. |
| `voice_fit.py` FAIL "voice runs … past the video" | Shorten the line and regenerate it. A designer may instead hold a full-screen end card longer if the video stays ≤ the length cap (record it in `design_overrides`). Never speed up the voice. |
| `build.py` preflight "shots[n] exceeds source duration" after holding a card longer | Lower that shot's `speed` so it uses the same source span (the card covers the frame). |

## 5. Manual fallback (always available)
Without Computer use, or when a step above keeps failing, Claude hands over `voice/<stem>.txt` and
`voice/<stem>.vrew_sheet.md`. You run the same steps in Vrew and save `<stem>.vrew.wav` + `<stem>.vrew.srt` into
`voice/`; Claude continues from section 3. Claude never claims a voice was generated unless it saw the exported file.

## 6. What is still not verified
- Setting the Vrew speed slider from the background.
- Vrew versions other than 5.0.0 / 5.0.1, other voices, the Vrew web app.
- Playback of the fitted voice track inside CapCut is reported by QA as UNVERIFIED (constructed audio template)
  until you open the draft once and hear it.
