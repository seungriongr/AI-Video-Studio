# Third-party software and assets

This repository contains only code and documents written for this project (MIT). It bundles **no** third-party code,
fonts, music, images, stickers, effects or CapCut/Vrew files.

| Used at runtime (not included) | Owner | How |
|---|---|---|
| macOS frameworks: AVFoundation, Vision, CoreGraphics, CoreText, AppKit | Apple | system frameworks |
| Python 3 standard library, Swift toolchain | PSF / Apple | Xcode Command Line Tools |
| CapCut Desktop | ByteDance / CapCut | your installation; we read/write its local draft files on your Mac |
| CapCut fonts, text effects, stickers, animations | CapCut / their creators | referenced by path from your own CapCut cache; subject to CapCut's terms |
| Vrew (optional TTS) | VoyagerX | your account; voice outputs subject to Vrew's terms |
| macOS `say` voices | Apple | tests only (synthetic voice) |
| OpenStreetMap data (via Overpass API) | © OpenStreetMap contributors, ODbL 1.0 | downloaded on demand by `geo.py`; every rendered map shows the credit |
| Nominatim geocoding | OpenStreetMap Foundation (usage policy: ≤ 1 request/s, identify the app) | optional, for branch coordinates; results cached |
Notes: `tests/fixtures/synthetic_base/` is a structural JSON skeleton (no media, text "Sample", ids/paths removed) used
only by automated tests. Music: only files you place in `Brand/` are treated as licensed. Check CapCut's and Vrew's
terms for commercial use of their resources and generated content.

## Ideas and knowledge (no code or text copied)
`references/critique.md` and `references/motion.md` are written in our own words. They draw on ideas from public
skill collections that were reviewed in December 2026 and are credited here:
vidmoat/skills (Apache-2.0 code, CC-BY-4.0 text: motion, caption and sound numbers),
echris6/motion-video-kit (MIT: independent review loop), anthropics/skills (Apache-2.0: blind comparison),
Vincentwei1021/video-shotcraft (Apache-2.0: feedback rules kept with the user's own words), motionmaxxing
(Apache-2.0: signs of machine-made motion), AmeerBashaK/claude-skills reel-craft (MIT: measured Reels pacing).
None of them is installed or run by this project.
