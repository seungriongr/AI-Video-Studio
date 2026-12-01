#!/bin/zsh
# AI Video Studio — one-step install / update (macOS).
#   ./install.sh                 install: config, workspace, Swift tools, Claude Code skills (user level), doctor
#   ./install.sh --project DIR   link the skills into DIR/.claude/skills instead of ~/.claude/skills
#   ./install.sh --update        git pull --ff-only, recompile, migrate config, doctor
#   ./install.sh --no-skills     do not touch any .claude/skills folder
# Never: installs apps, changes CapCut/Vrew, overwrites your config or existing skill folders, uses sudo.
set -euo pipefail
REPO="${0:A:h}"; S="$REPO/skills/video-director/scripts"
CFG_DIR="$HOME/.config/ai-video-studio"; CFG="${AVS_CONFIG:-$CFG_DIR/studio.json}"
say_ok()   { print -P "%F{green}✓%f $1"; }
say_warn() { print -P "%F{yellow}!%f $1"; }
die()      { print -P "%F{red}✗%f $1"; exit 1; }
MODE=install; TARGET="$HOME/.claude/skills"; LINK=1
while (( $# )); do
  case "$1" in
    --update) MODE=update ;;
    --project) shift; TARGET="${1:?--project needs a folder}/.claude/skills" ;;
    --no-skills) LINK=0 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) die "unknown option $1" ;;
  esac; shift
done

[[ "$(uname -s)" == Darwin ]] || die "macOS only (CapCut Desktop + AVFoundation/Vision)."
command -v python3 >/dev/null || die "python3 missing: install Xcode Command Line Tools (xcode-select --install)."
xcrun --find swiftc >/dev/null 2>&1 || die "Swift compiler missing: install Xcode Command Line Tools (xcode-select --install)."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || die "python3 >= 3.9 required."

if [[ $MODE == update ]]; then
  if [[ -d "$REPO/.git" ]]; then
    [[ -z "$(git -C "$REPO" status --porcelain)" ]] || die "local changes in $REPO — commit/stash them first (update never discards work)."
    OLD=$(cat "$REPO/VERSION"); git -C "$REPO" pull --ff-only; say_ok "updated $OLD -> $(cat "$REPO/VERSION")"
  else
    say_warn "not a git checkout: download the new release into $REPO, then run ./install.sh --update again"
  fi
fi

# 1 config (never overwritten; new keys are added by the migration below)
mkdir -p "${CFG:h}"
if [[ ! -f "$CFG" ]]; then cp "$REPO/config/studio.example.json" "$CFG"; say_ok "config created: $CFG (edit it to change folders/profile)"
else say_ok "config kept: $CFG"; fi
python3 -I - "$CFG" "$REPO/config/studio.example.json" <<'EOF'
import json, sys
cfg, ex = sys.argv[1:3]; c = json.load(open(cfg)); e = json.load(open(ex)); added = [k for k in e if k not in c]
for k in added: c[k] = e[k]
if added: json.dump(c, open(cfg, "w"), ensure_ascii=False, indent=2); print("  config migration: added", ", ".join(added))
EOF

# 2 workspace + scratch
eval "$(AVS_CONFIG="$CFG" python3 -I "$S/studio_config.py" --shell)"
for d in Input Brand Reference Projects Output Backup; do mkdir -p "$AVS_WORKSPACE/$d"; done
mkdir -p "$AVS_DRAFTS" "$AVS_BACKUP" "$AVS_FIXTURES" "$AVS_LIBRARY" "$AVS_SCRATCH/regress"
[[ "${AVS_MEDIA_DIR:A}" == "${HOME:A}/Movies/"* ]] || die "media_dir must be inside ~/Movies (CapCut is sandboxed): $AVS_MEDIA_DIR"
mkdir -p "$AVS_MEDIA_DIR"; say_ok "workspace: $AVS_WORKSPACE"

# 3 Swift tools
bash "$S/bootstrap.sh" >/dev/null 2>&1 || { bash "$S/bootstrap.sh"; die "Swift build failed (see above)"; }
say_ok "Swift tools compiled ($(ls "$S/bin" | wc -l | tr -d ' ') binaries)"

# 4 Claude Code skills (symlinks -> updates apply with git pull)
if (( LINK )); then
  mkdir -p "$TARGET"
  for sk in video-director video-voiceover; do
    if [[ -L "$TARGET/$sk" ]]; then ln -sfn "$REPO/skills/$sk" "$TARGET/$sk"
    elif [[ -e "$TARGET/$sk" ]]; then say_warn "$TARGET/$sk exists and is not our link — left untouched"; continue
    else ln -s "$REPO/skills/$sk" "$TARGET/$sk"; fi
    say_ok "skill linked: $TARGET/$sk"
  done
fi

cat "$REPO/VERSION" > "$CFG_DIR/installed_version" 2>/dev/null || true
print ""; AVS_CONFIG="$CFG" zsh "$REPO/doctor.sh" || true
print ""
print "Next: make your base draft once (see README → 'First run'):"
print "  python3 -I $S/make_base.py --from \"<name of a CapCut draft with 2 clips, 2 texts, 1 sticker>\""
