# Configuration

Two layers, both outside the code:

## 1. Machine config — `~/.config/ai-video-studio/studio.json` (or `$AVS_CONFIG`)
Created by `install.sh` from `config/studio.example.json`; never overwritten (new keys are added on `--update`).
| Key | Default | Meaning |
|---|---|---|
| `workspace` | `~/AI-Video-Studio-Workspace` | `Input/ Brand/ Reference/ Projects/ Output/ Backup/` |
| `scratch` | `<workspace>/.scratch` | test drafts, QA reports, caches, regression specs (safe to delete when idle) |
| `capcut_projects` | `~/Movies/CapCut/User Data/Projects/com.lveditor.draft` | CapCut's draft folder (install target only) |
| `media_dir` | `~/Movies/AI-Video-Studio-Media` | **must be inside ~/Movies** — CapCut is sandboxed; installed drafts read media from here |
| `draft_prefix` | `AVS_` | every draft we create starts with this; the installer refuses other names |
| `base_draft` | `AVS_BASE` | the style base inside `<scratch>/drafts` (`make_base.py`) |
| `profile` | `profiles/default` | brand profile folder (absolute or relative to the repo) |
Check the effective values: `python3 -I skills/video-director/scripts/studio_config.py`.

## 2. Brand profile — `profiles/<name>/`
| File | Purpose |
|---|---|
| `brand.json` | name, colours (`brand`, `ink`, `paper`, `muted`), languages, fonts per language, voice (tool/name/speed), max seconds, logo, end-card text, facts policy |
| `verified.json` | how CapCut resources looked when a person checked them on this Mac; arrow stickers' native directions; audio-template status |
| `feedback.md` | the review log and routing rules |
Keep a private brand profile **outside the repo** (point `profile` at an absolute path) if it contains company data.

## Other variables
`AVS_CONFIG` (config file path) · `AVS_REGRESS_SPECS` (regression spec folder) · `KEEP=1` for `tests/e2e.sh`.
