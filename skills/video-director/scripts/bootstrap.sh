#!/bin/bash
# Compile local Swift tools. Never installs software or modifies CapCut projects.
set -euo pipefail
[[ "$(uname -s)" == Darwin ]] || { echo 'BLOCKED: macOS required'; exit 1; }
command -v xcrun >/dev/null && xcrun --find swiftc >/dev/null || { echo 'BLOCKED: Xcode Command Line Tools required'; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d "$HERE/.bin-build.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
for name in probe_media analyze_video pan_track frames_sheet ref_scan qa_render preview_render audio_probe graphic make_test_media map_render frame_grab image_scan; do
  xcrun swiftc -O "$HERE/$name.swift" -o "$TMP/$name"
done
mkdir -p "$HERE/bin"
for name in probe_media analyze_video pan_track frames_sheet ref_scan qa_render preview_render audio_probe graphic make_test_media map_render frame_grab image_scan; do mv -f "$TMP/$name" "$HERE/bin/$name"; done
printf '%s\n' 'OK: Swift tools compiled. Next: make the base draft (make_base.py) and run doctor.sh.'
