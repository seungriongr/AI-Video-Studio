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

## 3. Moving an existing studio onto these scripts
If you already have a studio made with an older copy of the skill (paths and brand written into the scripts):
1. Back up your skill folder and scratch folder.
2. Write `studio.json` with your existing folders, prefix and base-draft name (names of old drafts keep working).
3. Make a private profile folder outside the repo: `brand.json` (from `profiles/default`), and copy your old
   `verified.json` and `feedback.md` into it; keep private notes (brand rules, reference analyses) there too.
4. Copy the old `library.json` / `library_cache.json` to `<scratch>/library/` and your regression specs + golden file to
   `<scratch>/regress/` (or set `AVS_REGRESS_SPECS`).
5. Prove it: rebuild a few real specs with the old and the new `build.py` into `<scratch>/drafts/_cmp/` and compare
   (only ids and timestamps may differ), then run `regress.py` — it must report 0 regressions.

## Other variables
`AVS_CONFIG` (config file path) · `AVS_REGRESS_SPECS` (regression spec folder) · `KEEP=1` for `tests/e2e.sh`.
