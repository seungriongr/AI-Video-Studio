# Independent review protocol

After structural and approximate visual QA, review with fresh eyes (separate reviewer/agent if available). Do not mark independent review performed if the same agent only restates its plan.

| Gate | Check | Failure policy |
|---|---|---|
| Technical | build/check, 1080×1920, ≤35s, own editable tracks, resources, input checksum | hard block |
| Facts/navigation | evidence ledger, shop/sign names, each turn/arrow, prices/hours/terminals, no unsupported promises | hard block; camera pan alone cannot confirm or disprove a turn |
| Visual | inspect storyboard/actual frames; readability, safe zones, focal point, contrast, style coherence | critical obstruction blocks; advisory aesthetics revise |
| Creative | hook matches payoff, purposeful cuts, no filler, sufficient arrival/service evidence | score and revise if necessary |
| Aesthetic/creative | after technical QA passes: independent critique on the motion preview (`critique.md`) — bland, monotonous, cheap, templated, over-decorated, emotionless; each finding with a better solution | concrete craft defects can block an approved/finished label under [finish-quality.md](finish-quality.md); resolve findings or disclose REVISE/UNVERIFIED status |
| Language/audio | three natural localizations, consistent facts, speech fits, pronunciation, mix and rights | factual/timing issues block; untested TTS or resource remains UNVERIFIED |

Use PASS / FAIL / WARN / UNVERIFIED / N/A; every finding has timestamp, observed evidence, severity and action. A pan mismatch is always a mandatory review WARN. Confirm true walking direction from successive frames/user; if unresolved omit the arrow or ask, never blindly flip it. Choose --no-loop when the style does not require a seamless loop. Review warnings against style rather than treating a generic threshold as universal.

`Projects/<project>/review.md`: version, spec path, QA report path, stage (spec / approximate storyboard / actual export), reviewer method, table of findings, creative rubric (hook, narrative, visual clarity, style coherence, viewer value each 1–5 with reasons), correction and residual risk. Fix each blocker, then iterate under **Adaptive iteration** below (new scratch name per build). If still blocked when it says stop, deliver diagnosis, not installation. If only real-render effects are unverified, deliver editable draft for explicit visual confirmation and state the limitation. After real export, inspect output duration, actual text, transitions, arrow, sound, privacy and language; update review status. Never claim the video is ready to publish before actual export review.

No technical error is not the same as best. A version that only passes QA is "correct", not "done": record the critique and the three changes in review.md. An aesthetic upgrade to the method itself is proven only by `bench.py` (blind old vs new on the same footage) plus the user's verdict.


## Adaptive iteration (replaces the old fixed "3 rebuilds" cap, owner decision 2026-12-08)
Iterate while the work still has real room to improve and the budget allows; never iterate for change's sake.
- **Every rebuild names what it fixes**: a FAIL, a defect a viewer would notice, or a rubric dimension ≤ 6/10 with a
  concrete fix. Prefer fixing the generic engine/rule when the issue would recur in other videos.
- **Measure each round** with an independent review (fresh agent or explicit second pass) on the same rubric, scored
  1–10, and log it (`area_guide.py score …`, or a line in `production_log.md`).
- **Continue** while the last round gained ≥ 0.3 overall, removed a FAIL, or removed a visible defect. The first two
  rounds are always allowed.
- **Stop** when any holds: two rounds in a row gained < 0.3 with no defect removed (plateau); the budget is used up;
  the remaining issues need a person (facts, licences, real export, taste calls the owner reserved).
- **Budget per version** (defaults; raise them in the project notes when a video matters more): ≤ 8 builds,
  ≤ 30 min machine time, ≤ 10 extra TTS credits (re-voice only when the copy changed), no paid service, ≤ 4
  independent reviews. `area_guide.py status <project>` prints builds, machine time, scores and continue/stop.
- Installation still needs: 0 FAIL, facts re-checked, Mode A regression unchanged, existing projects unchanged.

For this user's BeeLiber regional work, use [finish-quality.md](finish-quality.md) for the Anguk/DDM approved style, natural duration, phone-size typography and separate motion/listening acceptance. User acceptance and reviewer evidence are separate signals; neither should be invented.
