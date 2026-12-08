# Evidence-based feedback and learning

Use `<profile>/feedback.md` for routing. Store scoped observations with date, source/reference/project, context/language, evidence, proposed rule, confidence, owner/user approval and counterexamples. No automatic edits to global rules from a single project or reference.

| State | Criteria |
|---|---|
| Observed | visible/measured in a named source |
| Hypothesis | plausible inference, not measured |
| Experimental | tested in a named delivered draft |
| Approved | explicit user approval for the specified scope |
| Proven | repeatable successful evidence with context; no unsupported causal attribution |
| Deprecated | replaced or contradicted; keep reason and replacement |

Approved does not mean proven. If feedback conflicts, keep the narrower scope by default; surface conflicting instructions and retain the current approved rule until clarified. Technical resource verification requires actual render evidence and updates verified.json through the existing index workflow. Do not promote user data, temporary hours/prices or route details to global truth.

Optional manually supplied social metrics: platform, account/language, project, publish timestamp, observation window, views, watch time/completion, saves, shares, follows, CTA response and known confounders. Do not invent missing values or imply API access. Compare comparable windows/platforms and matched creative variants; log a hypothesis for next project rather than inferring causality from one viral example. Do not auto-publish or scrape/login without permission.

## How a taste rule is written
A rule learnt from feedback keeps four parts, so it stays a judgement aid rather than a mechanical limit: a stable id (e.g. `T-012`) · the principle in one sentence · the user's words verbatim with date and project · a self-check question to ask on the next cut. Taste rules never become FAIL checks; only facts, safety and technical limits do. Most owner feedback is a **preference with a scope** (this brand, this kind of video, this project), recorded as experience. It informs the next design but does not fence it in: creative freedom stays, and a new direction may break a preference when it is compared openly.
