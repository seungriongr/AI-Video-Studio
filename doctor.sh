#!/bin/zsh
# AI Video Studio — environment check. Prints OK / WARN / FAIL with the fix. Read-only (never changes anything).
#   ./doctor.sh            full check (incl. quick unit tests)
#   ./doctor.sh --fast     skip tests
REPO="${0:A:h}"; S="$REPO/skills/video-director/scripts"
fails=0; warns=0
ok()   { print -P "%F{green}OK  %f $1"; }
warn() { print -P "%F{yellow}WARN%f $1"; warns=$((warns+1)); }
fail() { print -P "%F{red}FAIL%f $1"; fails=$((fails+1)); }
print "AI Video Studio $(cat "$REPO/VERSION") — doctor"

[[ "$(uname -s)" == Darwin ]] && ok "macOS $(sw_vers -productVersion)" || fail "not macOS"
xcrun --find swiftc >/dev/null 2>&1 && ok "Swift: $(xcrun swiftc --version 2>/dev/null | head -1 | cut -c1-60)" || fail "Swift missing → xcode-select --install"
if command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then ok "python3 $(python3 -c 'import platform; print(platform.python_version())')"
else fail "python3 >= 3.9 missing → xcode-select --install"; fi
command -v say >/dev/null && ok "macOS 'say' (test voices)" || warn "'say' missing (only needed for tests)"

CFG="${AVS_CONFIG:-$HOME/.config/ai-video-studio/studio.json}"
if [[ -f "$CFG" ]]; then
  if python3 -I -c "import json,sys; json.load(open(sys.argv[1]))" "$CFG" 2>/dev/null; then ok "config: $CFG"; else fail "config is not valid JSON: $CFG"; fi
else fail "no config → ./install.sh"; fi
eval "$(AVS_CONFIG="$CFG" python3 -I "$S/studio_config.py" --shell 2>/dev/null)" || fail "studio_config.py failed"

missing=()
for t in probe_media analyze_video pan_track frames_sheet ref_scan qa_render audio_probe graphic make_test_media; do
  if [[ ! -x "$S/bin/$t" ]]; then missing+=$t; elif [[ "$S/$t.swift" -nt "$S/bin/$t" ]]; then missing+="$t(outdated)"; fi
done
(( ${#missing} == 0 )) && ok "Swift tools built" || fail "tools missing/outdated: ${missing[*]} → bash $S/bootstrap.sh"

[[ -d "${AVS_WORKSPACE:-/nonexistent}/Input" ]] && ok "workspace: $AVS_WORKSPACE" || fail "workspace missing → ./install.sh"
[[ "${AVS_MEDIA_DIR:A}" == "${HOME:A}/Movies/"* ]] && ok "media_dir inside ~/Movies: $AVS_MEDIA_DIR" || fail "media_dir must be inside ~/Movies (CapCut sandbox): $AVS_MEDIA_DIR"
[[ "$(stat -f %T "${HOME:A}" 2>/dev/null)" == apfs ]] \
  && ok "APFS (media staging uses free clones)" || warn "home is not APFS: media staging will make real copies (uses disk space)"
[[ -f "${AVS_PROFILE:-/nonexistent}/brand.json" ]] && ok "profile: $AVS_PROFILE" || fail "profile missing brand.json: $AVS_PROFILE"

if [[ -d /Applications/CapCut.app ]]; then
  ok "CapCut $(defaults read /Applications/CapCut.app/Contents/Info CFBundleShortVersionString 2>/dev/null) (tested with 9.5)"
else warn "CapCut not in /Applications → install CapCut Desktop (drafts can still be built and tested)"; fi
[[ -d "${AVS_CAPCUT_PROJECTS:-/nonexistent}" ]] && ok "CapCut draft folder: $AVS_CAPCUT_PROJECTS" \
  || warn "CapCut draft folder not found (open CapCut once, or set capcut_projects): $AVS_CAPCUT_PROJECTS"
if [[ -f "${AVS_BASE:-/nonexistent}/draft_info.json" ]]; then
  src=$(cat "$AVS_BASE/.avs_base_source" 2>/dev/null || echo unknown)
  [[ "$src" == synthetic* ]] && warn "base draft is SYNTHETIC (tests only) → make_base.py --from \"<your CapCut draft>\" --replace" || ok "base draft: $src"
else warn "no base draft yet → python3 -I $S/make_base.py --from \"<CapCut draft with 2 clips, 2 texts, 1 sticker>\""; fi
[[ -d /Applications/Vrew.app ]] && ok "Vrew installed (optional TTS)" || warn "Vrew not installed (optional: any TTS that exports audio works)"
if command -v claude >/dev/null || command -v codex >/dev/null; then ok "Claude Code or Codex CLI found"
else warn "agent CLI not on PATH (a supported desktop host works too)"; fi
for sk in video-director video-voiceover; do
  if [[ -n "${AVS_SKILLS_TARGET:-}" ]]; then
    [[ -e "$AVS_SKILLS_TARGET/$sk" ]] && ok "skill available: $AVS_SKILLS_TARGET/$sk" || warn "skill $sk not in requested destination"
  elif [[ -e "$HOME/.claude/skills/$sk" || -e "$HOME/.agents/skills/$sk" ]]; then
    ok "skill available for Claude Code or Codex: $sk"
  else warn "skill $sk not in global agent folders (fine if you used --project)"; fi
done
if [[ "$1" != --fast ]]; then
  python3 -I "$REPO/tests/test_portable.py" >/dev/null 2>&1 && ok "unit tests" || fail "unit tests failed → python3 -I tests/test_portable.py"
  python3 -I "$REPO/tests/test_area_pipeline.py" >/dev/null 2>&1 && ok "regional evidence tests" || fail "regional evidence tests failed → python3 -I tests/test_area_pipeline.py"
fi
print ""; print "doctor: $fails FAIL, $warns WARN"
(( fails == 0 ))
