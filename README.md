# AI Video Studio

**Claude Code / Codex skills + scripts that turn raw footage into editable CapCut drafts** — cuts, multi-language subtitles,
designed graphics, text effects, arrows, a fitted voice-over and music, each on its own track — with automatic visual,
audio, composition and negative-space QA. macOS · CapCut Desktop · Claude Code / Codex.

[中文](README_CN.md) · [한국어](README_KR.md) · Version `VERSION` · MIT License

> **Manual today:** the final MP4 export from CapCut. **New in 3.3.0:** with Claude **Computer use**, Claude can generate
> the voice in Vrew and export WAV + SRT (tested on one real 3-language project, supervised —
> [docs/VREW_AUTOMATION.md](docs/VREW_AUTOMATION.md)); without it you generate the voice yourself.
> Everything in between is automated — see [docs/CAPABILITIES.md](docs/CAPABILITIES.md).

## How it works
```
footage (Input/) ──► Claude + video-director skill
   analyse · plan · design · spec ──► narration ──► [TTS audio: you, or Claude in Vrew] ──► SRT re-cut ──► voice fit
   build CapCut draft ──► check ──► visual/audio/space QA (+ self-fix) ──► install as a NEW draft
                                                                  └─► [you: review + export MP4 in CapCut]
```
Claude makes the creative decisions (style, cut, wording, layout); verified scripts do the execution; QA catches what a
viewer would notice. Facts (routes, places, prices) are never invented: Claude asks when the footage does not show them.

## Requirements
macOS 13+ (Apple Silicon or Intel) · Xcode Command Line Tools (`xcode-select --install`, gives Swift + Python 3.9+) ·
[CapCut Desktop](https://www.capcut.com/) (tested 9.5) · [Claude Code](https://claude.com/claude-code) (CLI or desktop app) ·
optional: a TTS app that exports audio (Vrew 5.0 tested), Claude desktop app with Computer use + macOS Accessibility and
Screen Recording for Claude (to let Claude run Vrew), APFS home volume (free media clones).

## Install
```bash
git clone https://github.com/seungriongr/AI-Video-Studio.git ~/AI-Video-Studio && cd ~/AI-Video-Studio
./install.sh            # config, workspace, Swift tools, links the skills into ~/.claude/skills, runs doctor
./doctor.sh             # anytime: OK / WARN / FAIL with the fix
```
`install.sh --project <dir>` links skills into one project; `install.sh --update` updates safely.
For Codex, use `./install.sh --codex` to link into `~/.agents/skills` (or add `--project <dir>` for project-local `.agents/skills`).
Existing folders and unrelated skill links are preserved. Claude remains the default; no OS permission is changed.

Mode B can additionally use [current-source evidence, delivery-aware comparisons and measured narration](skills/video-director/references/regional-evidence.md) through `area_pipeline.py`. Website/Naver research and TTS are agent-orchestrated, not an unattended crawler or a CapCut export API.

### First run (once)
1. In CapCut, create a project with **2 video clips, 2 text boxes and 1 sticker** (anything), close CapCut.
2. `python3 -I skills/video-director/scripts/make_base.py --from "<that project's name>"`
3. Optional: put licensed music / logo in `~/AI-Video-Studio-Workspace/Brand/`; copy `profiles/default` to
   `profiles/<your-brand>`, edit `brand.json` (name, colours, languages, voice) and set `profile` in
   `~/.config/ai-video-studio/studio.json`.

## Use
1. Put footage in `~/AI-Video-Studio-Workspace/Input/`.
2. In Claude Code (in any folder): *"Use the video-director skill: make a 3-language route video from Input/<file> to <place>."*
3. Claude analyses, asks only for facts it cannot see, builds and QA-checks the drafts, and gives you the narration
   `.txt` for each language → generate the voice in your TTS app (or let Claude run Vrew via Computer use), save the
   audio + SRT into the project's `voice/` folder.
4. Claude fits the voice, rebuilds, checks, and installs **new** drafts into CapCut (it asks before quitting CapCut).
5. Open the draft in CapCut, review, export the MP4. Tell Claude what to change — feedback is routed to the right
   level (this video / your brand / a style / technical) and remembered.

## Folders
| Repo | |
|---|---|
| `skills/video-director/` | the director skill: `SKILL.md`, `references/` (design knowledge), `scripts/` (Python, Swift, shell) |
| `skills/video-voiceover/` | narration + TTS hand-off + voice fitting |
| `config/studio.example.json` | machine config template → `~/.config/ai-video-studio/studio.json` |
| `profiles/default/` | brand profile template (colours, fonts, languages, voice, verified resources, feedback log) |
| `examples/demo/` | a complete demo spec generator (synthetic footage) |
| `tests/` | unit tests, synthetic end-to-end test, sanitised fixtures |
| `docs/` | capabilities, config, architecture, workflow, development, third-party notes |
Workspace (default `~/AI-Video-Studio-Workspace`): `Input/ Brand/ Reference/ Projects/ Output/ Backup/` + `.scratch/`.

## Docs
[Capabilities](docs/CAPABILITIES.md) · [Configuration](docs/CONFIG.md) · [Workflow](docs/WORKFLOW.md) · [Vrew automation](docs/VREW_AUTOMATION.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Development](docs/DEVELOPMENT.md) · [Third-party](docs/THIRD_PARTY.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## Safety
Never modifies existing CapCut projects (new folders only; a snapshot proves nothing else changed) · never changes your
footage (checksums) · never logs in, buys (TTS credits included), publishes or quits apps without asking · media for CapCut is cloned into a
folder inside `~/Movies` because CapCut is sandboxed.

## Not affiliated
Independent project; not affiliated with CapCut/ByteDance, Vrew/VoyagerX or Anthropic. It reads/writes CapCut's local
draft files on your own Mac; the draft format is undocumented and may change between CapCut versions.

## License
MIT — see [LICENSE](LICENSE).
