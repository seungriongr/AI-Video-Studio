# Development guide

## Setup
`./install.sh --no-skills` (or with skills) · `./doctor.sh` · `python3 -I tests/test_portable.py` · `zsh tests/e2e.sh`.
No third-party Python packages; Swift uses only Apple frameworks. Run Python with `-I` (isolated) as the scripts do.

## Making a change
1. Branch from `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.
2. Change code; keep paths/brand in `studio_config.py` + profiles (never hard-code a user path or brand value).
3. Run unit + e2e tests; if you touched build/qa/voice/layout logic, also run `regress.py` on your own private specs.
4. Log non-obvious problems in `skills/video-director/references/pitfalls.md` (no private names/paths).
5. Update `CHANGELOG.md` (Unreleased) and open a PR (template asks for test evidence and the capability status).

## Versioning
Semantic versions in `VERSION` (`MAJOR.MINOR.PATCH`): MAJOR = spec/config format changes that need migration,
MINOR = new capability, PATCH = fixes/docs. Release: bump `VERSION`, move CHANGELOG entries under the version, tag
`vX.Y.Z` on `main`. Users update with `./install.sh --update` (fast-forward only; config migration adds new keys).

## Status tracking
Capability status lives in `docs/CAPABILITIES.md` (Verified / Tested / Manual / Planned) — update it in the same PR.
Use GitHub Issues with labels `bug`, `capability`, `capcut-format`, `docs`, `good first issue`; milestones per version.

## Testing without CapCut
`tests/e2e.sh` builds from a synthetic base and synthetic footage and installs into a fake CapCut folder; CI runs it on
macOS. Drafts built from the synthetic base are for checks only — do not open them in CapCut.
