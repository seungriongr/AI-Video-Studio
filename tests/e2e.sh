#!/bin/zsh
# End-to-end test in a throw-away environment (no private data, no real CapCut projects touched):
# synthetic footage -> spec -> narration -> test voice (macOS say) -> voice fit (audio + tool-SRT path) -> build -> check -> QA (+space)
# -> space fill -> rebuild -> QA -> install into a FAKE CapCut folder -> EXISTING_UNCHANGED.
# usage: tests/e2e.sh            (uses $AVS_CONFIG if set, otherwise creates a temp config)
set -euo pipefail
REPO="${0:A:h:h}"; S="$REPO/skills/video-director/scripts"; V="$REPO/skills/video-voiceover/scripts"
TMP="$(mktemp -d /tmp/avs-e2e.XXXXXX)"
MEDIA="$HOME/Movies/AVS-e2e-$(basename "$TMP")"          # must be inside ~/Movies (CapCut sandbox rule)
cleanup() { rm -rf "${TMP:?}"; rm -rf "${MEDIA:?}"; }
trap cleanup EXIT
mkdir -p "$TMP/capcut" "$TMP/capcut/AVS_existing_user_project"; echo '{"keep":"me"}' > "$TMP/capcut/AVS_existing_user_project/draft_info.json"
cat > "$TMP/studio.json" <<EOF
{"workspace": "$TMP/ws", "scratch": "$TMP/scratch", "capcut_projects": "$TMP/capcut", "media_dir": "$MEDIA",
 "draft_prefix": "AVS_", "base_draft": "AVS_BASE", "profile": "profiles/default"}
EOF
export AVS_CONFIG="$TMP/studio.json"
step() { print -P "%F{cyan}== $1%f"; }
[[ -x "$S/bin/qa_render" && -x "$S/bin/preview_render" && -x "$S/bin/make_test_media" ]] || { step bootstrap; bash "$S/bootstrap.sh"; }
step "synthetic footage";  "$S/bin/make_test_media" "$TMP/demo.mp4" 24
step "base (synthetic)";   python3 -I "$S/make_base.py" --synthetic
P="$TMP/ws/Projects/2026-01-01_demo"
step "spec";               python3 -I "$REPO/examples/demo/make_demo.py" "$TMP/demo.mp4" "$P" en
cd "$P"
python3 -I "$S/validate_spec.py" work/DEMO_v1.base.json --files
step "narration";          python3 -I "$S/voice_script.py" work/DEMO_v1.base.json voice/DEMO_v1.narration.json voice/DEMO_v1
python3 -I "$V/vrew_sheet.py" voice/DEMO_v1 "test voice" >/dev/null
step "test voice (say)";   python3 -I -c "print(' [[slnc 300]] '.join(l.strip() for l in open('voice/DEMO_v1.txt') if l.strip()))" > voice/DEMO_v1.say.txt
say -v Samantha -r 210 -f voice/DEMO_v1.say.txt -o voice/DEMO_v1.testvoice.aiff
step "voice fit";          python3 -I "$S/voice_fit.py" work/DEMO_v1.base.json voice/DEMO_v1.json voice/DEMO_v1.testvoice.aiff work/DEMO_v1.voice.json
step "tool SRT path";      python3 -I - "$S" <<'PY'
import json, runpy, subprocess, sys
S = sys.argv[1]; vf = runpy.run_path(f"{S}/voice_fit.py"); ss = runpy.run_path(f"{S}/srt_split.py")
rows = [r["text"] for r in json.load(open("voice/DEMO_v1.json"))]
segs = json.loads(subprocess.run([f"{S}/bin/audio_probe", "voice/DEMO_v1.testvoice.aiff", "--min-gap", "0.08", "--thr", "-45"],
                                 capture_output=True, text=True, check=True).stdout)["segments"]
b = vf["group"](segs, rows, "en")                   # like a TTS tool: rows 1+2 in ONE cue, the rest one cue each
cues = [(b[0][0], b[1][1], rows[0] + " " + rows[1])] + [(x0, x1, t) for (x0, x1), t in zip(b[2:], rows[2:])]
open("voice/DEMO_v1.tool.srt", "w").write("".join(f"{i}\n{ss['ts'](a)} --> {ss['ts'](z)}\n{t}\n\n" for i, (a, z, t) in enumerate(cues, 1)))
PY
python3 -I "$S/srt_split.py" voice/DEMO_v1.tool.srt voice/DEMO_v1.json voice/DEMO_v1.testvoice.aiff voice/DEMO_v1.rows.srt
python3 -I "$S/voice_fit.py" work/DEMO_v1.base.json voice/DEMO_v1.json voice/DEMO_v1.testvoice.aiff work/DEMO_v1.voice_srt.json --srt voice/DEMO_v1.rows.srt
D="$TMP/scratch/drafts"
step "build + check";      python3 -I "$S/build.py" "$D/AVS_BASE" "$D/AVS_Demo_EN_demo_v1a_20260101" work/DEMO_v1.voice.json
python3 -I "$S/check.py" "$D/AVS_Demo_EN_demo_v1a_20260101"
step "QA + space";         python3 -I "$S/qa.py" "$D/AVS_Demo_EN_demo_v1a_20260101" en --no-loop --spec work/DEMO_v1.voice.json || true
step "space fill";         python3 -I "$S/space_fill.py" work/DEMO_v1.voice.json "$D/AVS_Demo_EN_demo_v1a_20260101" specs/DEMO_v1.json --graphics graphics/space
step "rebuild + QA";       python3 -I "$S/build.py" "$D/AVS_BASE" "$D/AVS_Demo_EN_demo_v1_20260101" specs/DEMO_v1.json
python3 -I "$S/check.py" "$D/AVS_Demo_EN_demo_v1_20260101"
python3 -I "$S/qa.py" "$D/AVS_Demo_EN_demo_v1_20260101" en --no-loop --spec specs/DEMO_v1.json
step "install into FAKE CapCut folder"
mkdir -p "$TMP/fakebin"
cat > "$TMP/fakebin/pgrep" <<'MOCK'
#!/bin/sh
exit "${AVS_TEST_PROCESS_STATUS:-1}"
MOCK
chmod +x "$TMP/fakebin/pgrep"
for ST in 0 2; do
  if PATH="$TMP/fakebin:$PATH" AVS_TEST_PROCESS_STATUS=$ST zsh "$S/install_draft.sh" AVS_Demo_EN_demo_v1_20260101 > "$TMP/install-guard.log" 2>&1; then
    print "installer accepted running/unknown process status"; exit 1
  fi
  [[ ! -e "$TMP/capcut/AVS_Demo_EN_demo_v1_20260101" ]] || { print "guard wrote a draft"; exit 1; }
done
OUT=$(PATH="$TMP/fakebin:$PATH" AVS_TEST_PROCESS_STATUS=1 zsh "$S/install_draft.sh" AVS_Demo_EN_demo_v1_20260101 2>&1); print -r -- "$OUT"
[[ "$OUT" == *EXISTING_UNCHANGED* ]] || { print "install did not prove existing drafts unchanged"; exit 1; }
[[ "$(cat "$TMP/capcut/AVS_existing_user_project/draft_info.json")" == '{"keep":"me"}' ]] || { print "existing project modified!"; exit 1; }
grep -q "$MEDIA" "$TMP/capcut/AVS_Demo_EN_demo_v1_20260101/draft_info.json" || { print "media not staged under ~/Movies"; exit 1; }
step "preview + blind bench (old vs new)"
BO="$TMP/scratch/bench/demo"
python3 -I "$S/bench.py" "$D/AVS_Demo_EN_demo_v1a_20260101" "$D/AVS_Demo_EN_demo_v1_20260101" "$BO"
for f in X.mp4 Y.mp4 X_strip.jpg Y_strip.jpg brief.md .key.json; do [[ -s "$BO/$f" ]] || { print "bench missing $f"; exit 1; }; done
grep -q "AVS_" "$BO/brief.md" && { print "brief leaks a draft name"; exit 1; }
python3 -I "$S/bench.py" "$D/AVS_Demo_EN_demo_v1a_20260101" "$D/AVS_Demo_EN_demo_v1_20260101" "$BO" >/dev/null 2>&1 && { print "bench must refuse a non-empty folder"; exit 1; }
step "studio.py: state, cost log, analysis cache, cleanup"
ST=$(python3 -I "$S/studio.py" status "$P"); print -r -- "$ST"
[[ "$ST" == *"installed  AVS_Demo_EN_demo_v1_20260101"* ]] || { print "status did not see the installed draft"; exit 1; }
python3 -I "$S/studio.py" log "$P" rebuild 1 "space fill" >/dev/null; python3 -I "$S/studio.py" open "$P" "test question" >/dev/null
RS=$(python3 -I "$S/studio.py" resume "$P"); [[ "$RS" == *"rebuild 1"* && "$RS" == *"test question"* ]] || { print "resume lost the cost log / open question"; exit 1; }
A1=$(python3 -I "$S/studio.py" analyse "$P" "$TMP/demo.mp4"); A2=$(python3 -I "$S/studio.py" analyse "$TMP/ws" "$TMP/demo.mp4")
[[ "$A1" == analysed* && "$A2" == "cache hit"* ]] || { print "analysis cache: $A1 / $A2"; exit 1; }
PL=$(python3 -I "$S/studio.py" clean --plan "AVS_Demo_EN_demo_v1a_*" AVS_BASE); print -r -- "$PL"
[[ "$PL" == *"refused AVS_BASE"* && -d "$D/AVS_Demo_EN_demo_v1a_20260101" ]] || { print "cleanup plan must refuse the base and move nothing"; exit 1; }
python3 -I "$S/studio.py" clean --apply "$(print -r -- "$PL" | grep -o '/[^ ]*clean_plan_[0-9-]*\.json' | head -1)"
[[ ! -d "$D/AVS_Demo_EN_demo_v1a_20260101" && -d "$D/AVS_BASE" && -d "$D/AVS_Demo_EN_demo_v1_20260101" ]] || { print "cleanup moved the wrong drafts"; exit 1; }
print -P "%F{green}E2E OK%f  (storyboard: $TMP/scratch/qa/AVS_Demo_EN_demo_v1_20260101/storyboard.jpg — deleted on exit; set KEEP=1 to keep)"
if [[ -n "${KEEP:-}" ]]; then trap - EXIT; print "kept: $TMP"; fi
exit 0
