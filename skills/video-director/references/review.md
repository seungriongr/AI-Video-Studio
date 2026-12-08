# Independent review protocol

After structural and approximate visual QA, review with fresh eyes (separate reviewer/agent if available). Do not mark independent review performed if the same agent only restates its plan.

| Gate | Check | Failure policy |
|---|---|---|
| Technical | build/check, 1080×1920, ≤35s, own editable tracks, resources, input checksum | hard block |
| Facts/navigation | evidence ledger, shop/sign names, each turn/arrow, prices/hours/terminals, no unsupported promises | hard block; camera pan alone cannot confirm or disprove a turn |
| Visual | inspect storyboard/actual frames; readability, safe zones, focal point, contrast, style coherence | critical obstruction blocks; advisory aesthetics revise |
| Creative | hook matches payoff, purposeful cuts, no filler, sufficient arrival/service evidence | score and revise if necessary |
| Aesthetic/creative | after technical QA passes: independent critique on the motion preview (`critique.md`) — bland, monotonous, cheap, templated, over-decorated, emotionless; each finding with a better solution | never a hard block; the top three changes are made or explicitly declined with a reason |
| Language/audio | three natural localizations, consistent facts, speech fits, pronunciation, mix and rights | factual/timing issues block; untested TTS or resource remains UNVERIFIED |

Use PASS / FAIL / WARN / UNVERIFIED / N/A; every finding has timestamp, observed evidence, severity and action. A pan mismatch is always a mandatory review WARN. Confirm true walking direction from successive frames/user; if unresolved omit the arrow or ask, never blindly flip it. Choose --no-loop when the style does not require a seamless loop. Review warnings against style rather than treating a generic threshold as universal.

`Projects/<project>/review.md`: version, spec path, QA report path, stage (spec / approximate storyboard / actual export), reviewer method, table of findings, creative rubric (hook, narrative, visual clarity, style coherence, viewer value each 1–5 with reasons), correction and residual risk. Fix each blocker; maximum 3 corrective builds per version with new scratch names. If still blocked, deliver diagnosis, not installation. If only real-render effects are unverified, deliver editable draft for explicit visual confirmation and state the limitation. After real export, inspect output duration, actual text, transitions, arrow, sound, privacy and language; update review status. Never claim the video is ready to publish before actual export review.

No technical error is not the same as best. A version that only passes QA is "correct", not "done": record the critique and the three changes in review.md. An aesthetic upgrade to the method itself is proven only by `bench.py` (blind old vs new on the same footage) plus the user's verdict.
