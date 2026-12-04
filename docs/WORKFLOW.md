# Workflow (one video, three languages)

| # | Who | What | Output |
|---|---|---|---|
| 1 | You | shoot, copy to `Input/`, tell Claude the goal (e.g. route to a shop, service explainer) | — |
| 2 | Claude | probe + checksum, analyse footage (sheets, pan, signs), shot roles, confirmed route | `Projects/<date_place>/plan.md` |
| 3 | You (only if needed) | confirm facts the footage does not show (turns, names, prices, hours) | answers |
| 4 | Claude | concept + style, design (graphics), specs per language, narration | `specs/`, `voice/*.txt` |
| 5 | Claude | build → check → QA (storyboard) → auto-layout / space fill → rebuild (≤3 rounds) | drafts in scratch, QA reports |
| 6 | You, or Claude via Computer use (Vrew, supervised) | generate the voice from `voice/<stem>.txt`, export WAV + SRT to `voice/`; `srt_split.py` re-cuts the SRT per row | `<stem>.vrew.wav`, `.vrew.srt`, `.vrew.rows.srt` |
| 7 | Claude | voice fit → rebuild → QA (audio sync/levels) | `work/<stem>.voice.json` |
| 8 | Claude (asks first) | quit CapCut, install NEW drafts (snapshot proves nothing else changed) | drafts in CapCut |
| 9 | You | review in CapCut, export the MP4, give feedback | MP4 |
| 10 | Claude | route feedback (one-off / brand / style / localisation / technical), next version | `notes.md`, profile |
Typical Claude prompts: "make the 3-language video from Input/x.mov to <shop>", "the opening is too long",
"arrows are too small in all videos from now on" (→ promoted to a style rule), "compare the export on my Desktop with
the storyboard".
