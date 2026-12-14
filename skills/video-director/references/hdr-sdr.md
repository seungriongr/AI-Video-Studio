# Mode A — HDR footage to an SDR route video

Use this only for filmed Mode A routes when source HDR appears too bright in an SDR preview. Mode B regional maps, comparisons and their active release are independent. Do not apply a whole-video darkening filter to maps, captions or brand-yellow graphics.

## Inspect before grading

Read actual stream transfer, primaries, matrix and Dolby Vision base-layer metadata with ffprobe. HLG (`arib-std-b67`) and PQ (`smpte2084`) need a deliberate SDR mapping; an SDR input must not be tone-mapped again. Supported Dolby Vision profile8 uses only its metadata-confirmed compatible HLG/PQ/SDR base; this is not Dolby Vision RPU rendering. Unsupported profiles, conflicting metadata or unknown transfer require manual review, not a guessed conversion.

The Mobile test showed bright white steps/walls after a Mobius conversion; reprocessing the original HDR cuts with Hable roll-off retained clearer stair/door texture. Hable, reference white100nits and peak10 are a starting grading choice, not measured camera mastering metadata or a universal recipe. Inspect the actual source; adjust per scene if necessary. Truly clipped capture detail cannot be recovered by darkening, AI or sharpening.

## Additive preparation before graphics

```
python3 -I skills/video-director/scripts/hdr_sdr.py spec.json NEW-grade-dir --mode A \
  --ffmpeg /path/to/ffmpeg --ffprobe /path/to/ffprobe \
  --curve hable --peak 10 --npl 100
```

The helper requires existing media tools; it does not install dependencies or change permissions. It checks the spec and metadata before creating a new directory. For selected HDR shots it renders upright, correctly tagged Rec.709 SDR source cuts with the planned speed already baked in; the output spec sets those cuts to src0/speed1 while preserving timeline durations, overlays and narration. Confirmed Rec.709 SDR shots remain untouched; conflicting SDR matrix tags also require review. Non-frame-aligned windows get enough output frames rounded upward while the original timeline duration stays exact; a last-frame hold covers only the sub-frame remainder, without reading past the selected source window. Build a separately named draft from the returned `spec.json` through the normal A workflow. Do not manually edit CapCut JSON.

This helper handles explicitly muted footage only. If original ambience is required, preserve it separately before using it; never silently remove sound. Source audio, voice and music decisions stay with the normal route workflow. It does not spend TTS quota or regenerate unchanged narration. Store originals, source hashes, grading parameters, original source-time/speed mapping and each output hash in `receipt.json`. Existing output directories are refused; failed renders have no final spec and remain diagnostic artifacts. Originals and old drafts are never overwritten.

## Validate the result, not just the tags

Compare matched old/new frames at the storefront, bright pavement/white stairs, shaded corridor, glass entrance and any visible skin. Keep natural contrast and shadow readability; do not crush indoor detail to fix outdoor highlights. Look for hue shifts, banding, clipped white signs, abrupt exposure changes and rotation/crop mistakes. Brand graphics and titles must be composited after source correction, preserving their colors and readability.

Verify new source/preview Rec.709 transfer/primaries/matrix, full video decode, expected duration/frame count and unchanged narration clock/audio. A metadata tag or QA0FAIL does not prove visual recovery or subjective listening. Keep a before/after artifact and concrete review notes; grade further when a scene still fails. Report unsupported metadata or true clipped detail rather than claiming recovery. A preview is not a native CapCut export; no-homepage tests stay uninstalled and do not require quitting CapCut. Do not upload real source media, voice, approved reference videos, or personal paths to the repository.
