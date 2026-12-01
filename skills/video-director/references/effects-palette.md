# Design rules in three tiers + effects palette (V3.0.3, 2026-12-01 — user decision, brand-level)

Creative diversity is not forced difference. A design that works may be reused; the director decides from footage,
audience and goal whether to innovate. Rules come in three tiers:

| Tier | What | How the tools treat it |
|---|---|---|
| **L1 Hard constraints** | facts / route truth, footage safety (originals untouched, no private moments), licences, legal timeline (≤ 35 s, no overlaps, in range), text off-canvas, text × text overlap, voice completeness & sync | FAIL — blocks install; never overridden |
| **L2 Design defaults** | below (§1) | WARN — may be broken with a design reason: write `"why": "…"` on that text in the spec (or `"design_overrides": {"<check>": "…"}` for the whole video) → qa.py reports it as INFO "intentional" |
| **L3 Creative freedom** | narrative, composition, effect combination, rhythm, colour, opening & ending, whether to innovate or reuse | no check — the director decides and records the reasoning in plan.md |

## 1. L2 design defaults (break them when the design is better for it — say why)
| Default | Why it is the default | Typical good reasons to break it |
|---|---|---|
| Fonts per language (zh-hant / ja / en .ttf), brand yellow `#FFC700` as the accent | brand recognition | a style that is itself a brand moment (launch, collab) |
| Subtitles: white, thin black stroke, one yellow keyword, no 花字 | readable on any street footage | a story/viral style where captions ARE the design (e.g. comic speech bubbles) |
| Subtitles keep a stable home position | the eye knows where to read | a sign/face/subject sits there; a shot whose composition calls for the other band |
| Text off faces, readable signs and the focal area (attention ≤ 0.45) | let the footage speak | the text names/points at that very thing (arrival label next to the shop, "this sign!" callout) |
| One headline at a time; ≤ 4 overlays on screen | hierarchy, calm | an intentional info-burst (checklist, recap card) |
| ≤ 2 text-effect families per video, HOOK and ARRIVAL share one (bookend) | coherence | a narrative turn that changes mood (problem → solution), a collage style |
| Keep IG UI zones clear | buttons cover them | none for subtitles; decorative elements may enter |

## 2. Roles (vocabulary, not a template)
HOOK title · ARRIVAL/CTA title · subtitle · DIRECTION (glyph arrow + "black and yellow", or a library arrow sticker,
see `<profile>/verified.json` arrow_native) · STEP/progress tag · CARD · celebration sticker. A video uses the roles its story needs.

## 3. Effect families on this Mac (names from `library.md`)
| Family | Library names | Often fits |
|---|---|---|
| Retro 3D | 复古黄色立体字体 · ART EN 3D RETRO SIMPLE COMIC | playful route videos |
| Clean brand | black and yellow · 078 (verified) | Clean/Map guides |
| Paper / hand-made | ART Paper EN - Paper · ART EN HAND-DRAWN M7 Watercolor | save-worthy cards |
| Pop gradient | ART EN Effect Pink Blue Gradient 3D · ART EN DYNAMIC COMIC M6 PURPLE · Title ART EN Multicolor Theme effect | viral hooks |
| Pixel / game | ART EN PIXEL M9 YELLOW STROKE · Pixelated Up Arrow | countdown / speedrun |
| Mood | cc_lv_余晖渐隐之时 | cinematic, sunset/night |
| (pending) "FF…" | user's downloaded resources starting with "FF" — not on this Mac's index yet | use once in any draft → index_library.py → add here |
Unverified looks are fine to use; list them as UNVERIFIED and record the user's verdict in `<profile>/verified.json`.

## 4. L3 — what the director weighs (no quotas)
Hook type · title family · direction system · progress system · card · subtitle band · ending (loop / CTA /
celebration) · pace · colour. Before changing a design that the user approved, ask: does this footage, audience or goal
need something different? If not, reuse it. Record "kept because…" or "changed because…" in plan.md.

## 5. Composition tools
Measured by qa.py (Vision faces, accurate OCR, attention heat 16×8); proposed by `auto_layout.py`, which weighs
semantic links (a text that names a visible sign/landmark stays near it without covering it; an ARRIVAL title stays
near the destination; an arrow stays at its turn height), visual balance (overlays not all piled in one third) and
calm areas. `"layout": "fixed"` on a text = auto_layout never moves it. Always compare storyboards by eye; reject a
move that looks worse (2026-12-01: v1 pushed all subtitles into the focal centre — fixed).
