#!/bin/zsh
# Copy finished test drafts into CapCut's real draft folder as NEW folders, then prove nothing else changed.
# Never overwrites. Refuses while CapCut is running (CapCut rewrites its index on quit).
# Media outside ~/Movies is APFS-cloned to <media_dir> (inside ~/Movies) first (stage_media.py) — CapCut's sandbox can't read it otherwise.
# usage: install_draft.sh <draft_name> [draft_name...]      (names inside <scratch>/drafts, see studio_config.py)
set -euo pipefail
HERE="${0:A:h}"
eval "$(python3 -I "$HERE/studio_config.py" --shell)"
TEST="$AVS_DRAFTS"
D="$AVS_CAPCUT_PROJECTS"
[[ -d "$D" ]] || { echo "CapCut draft folder not found: $D (open CapCut once, or fix capcut_projects in $AVS_CONFIG_FILE)"; exit 1; }
CAPCUT_STATUS=0
pgrep -x CapCut >/dev/null 2>&1 || CAPCUT_STATUS=$?
case "$CAPCUT_STATUS" in
  0) echo "CAPCUT_RUNNING: save work and obtain authorization before a normal quit; installer will not quit it"; exit 2 ;;
  1) ;; # definitely not running
  *) echo "CAPCUT_STATE_UNKNOWN: process inspection failed; do not install"; exit 2 ;;
esac
[[ $# -gt 0 ]] || { echo "supply draft names"; exit 1; }
typeset -A SEEN
for n in "$@"; do
  [[ "$n" == ${AVS_DRAFT_PREFIX}* && "$n" != */* && "$n" != *\\* && "$n" != *$'\n'* && "$n" != "$AVS_BASE_DRAFT" ]] || { echo "invalid draft name: $n"; exit 1; }
  [[ -z "${SEEN[$n]-}" ]] || { echo "duplicate draft name: $n"; exit 1; }; SEEN[$n]=1
  [[ ! -L "$TEST/$n" && ! -e "$D/.$n.copying" && ! -L "$D/.$n.copying" ]] || { echo "unsafe source or staging path: $n"; exit 1; }
  [[ -d "$TEST/$n" ]] || { echo "no such test draft: $n"; exit 1; }
  [[ -e "$D/$n" || -L "$D/$n" ]] && { echo "already in CapCut, refusing to overwrite: $n (build under a new name)"; exit 1; }
  python3 -I "$HERE/check.py" "$TEST/$n" >/dev/null || { python3 -I "$HERE/check.py" "$TEST/$n"; exit 1; }
done
STAMP=$(date +%Y%m%d-%H%M%S); SNAP="$AVS_BACKUP/realdrafts_before_install_$STAMP.txt"
mkdir -p "$AVS_BACKUP"
( cd "$D" && find . -type f -print0 | sort -z | xargs -0 shasum ) > "$SNAP"
for n in "$@"; do
  TMP="$D/.$n.copying"
  rsync -a --exclude '*.mcpbak-*' --exclude '*.postfixbak-*' --exclude '*.tmp' --exclude '.locked' "$TEST/$n/" "$TMP/"
  python3 -I - "$TMP/draft_meta_info.json" "$D/$n" "$D" <<'EOF'
import json, os, sys
p, fold, root = sys.argv[1:]
j = json.load(open(p)); j["draft_fold_path"] = fold; j["draft_root_path"] = root
t = p + ".w"; json.dump(j, open(t, "w"), ensure_ascii=False, separators=(",", ":")); os.replace(t, p)
EOF
  python3 -I "$HERE/stage_media.py" "$TMP"        # CapCut is sandboxed: media must live under ~/Movies (APFS clones)
  mv "$TMP" "$D/$n"
  python3 -I "$HERE/check.py" "$D/$n" >/dev/null && echo "installed $n" || { python3 -I "$HERE/check.py" "$D/$n"; exit 4; }
  if grep -rlF --exclude=avs_media_map.json "$AVS_SCRATCH" "$D/$n" >/dev/null; then echo "WARNING: test path still referenced in $n"; fi
done
EXCL=(); for n in "$@"; do EXCL+=(-path "./$n" -prune -o); done
( cd "$D" && find . "${EXCL[@]}" -type f -print0 | sort -z | xargs -0 shasum ) | diff -q "$SNAP" - >/dev/null \
  && echo "EXISTING_UNCHANGED (snapshot $SNAP)" || { echo "WARNING: other CapCut files changed, see: diff $SNAP"; exit 3; }
