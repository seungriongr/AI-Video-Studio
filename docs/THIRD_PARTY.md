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
Notes: `tests/fixtures/synthetic_base/` is a structural JSON skeleton (no media, text "Sample", ids/paths removed) used
only by automated tests. Music: only files you place in `Brand/` are treated as licensed. Check CapCut's and Vrew's
terms for commercial use of their resources and generated content.
