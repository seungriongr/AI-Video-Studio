# Graphic Design Intelligence (2026-12-01)

How brand videos are designed as GRAPHICS, not as text dropped on footage. Principles here are general (L2 defaults or
L3 judgement, see `effects-palette.md` for tiers); project decisions live in `Projects/<project>/notes.md`.
Tools: `scripts/design_kit.py` (components) → `bin/graphic` (PNG) → spec `graphics` (own overlay tracks, below texts);
every word stays an editable CapCut text on top. Measured by qa.py (faces / signs / attention, analysed AFTER graphics).

## 1. Hierarchy — decide the reading order before placing anything
1 headline (the promise) → 2 navigation signal (arrow / progress) → 3 subtitle (the voice) → 4 labels (STEP, place).
Contrast comes from SIZE, WEIGHT, COLOUR and SPACE — never from outlining everything.
| Level | Size on 1080×1920 | Colour | Treatment |
|---|---|---|---|
| Headline | 84–110 px | white (or ink on brand) | soft shadow or scrim, no outline |
| Sub-headline / promise | 56–64 px | white, 1 key phrase in brand yellow | shadow |
| Subtitle (voice) | 44–52 px | white | gradient scrim + soft shadow; outline only on chaotic footage |
| Label / STEP | 30–36 px | brand yellow label + white text | on a component (bar, chip) |
| Micro (footer, source) | 26–32 px | muted #6B6B6B on paper | — |
Type scale ratio ≈ 1.25–1.5 between levels. CapCut system fonts are one weight → build hierarchy with size and colour;
a 花字 is a deliberate accent (one family), not the default.

## 2. Colour roles (brand system)
Ink #141414 · Paper #FFFFFF · Brand #FFC700 (accent: action, progress, keywords, CTA) · Muted #6B6B6B · Scrim black 35–70 %.
Yellow is a signal: if everything is yellow nothing is. ≤ 10–15 % of a frame's text area in brand yellow (L2).
Yellow text on bright footage needs a dark base (chip, scrim); ink on yellow for brand fields.

## 3. Wayfinding / information graphics (airport & metro signage logic)
- Pictogram arrows in a disc (consistent shape, size, colour) beat text arrows and decorative stickers.
- Numbered sequence = same numbers everywhere (card ① … ④, progress STEP n/4, voice "第一彎").
- Progress must SHOW progress: segmented bar (done / current = brand, upcoming = 35 % white) + "STEP n/N" + where.
- A route card is an information graphic: panel + header band + numbered nodes on a line + direction pictograms +
  short labels (landmark + action) + footer instruction. One idea per row; landmark names exactly as on signs.
- Distances/times only if confirmed (L1).

## 4. Layout & composition
- Grid: margins 90 px left/right, top safe 120 px (status bar), bottom 384 px (IG UI), right column 130 px in the lower half.
- Align text blocks to a column edge (editorial left/right alignment) instead of centring everything; balance text
  against the subject (subject left → text right).
- Never cover faces, readable signs or the subject the shot is about — unless the text names it (arrival label).
- Leave breathing space: ≥ 1 line-height between blocks; group related items (chip + headline + sub).
- Multilingual groups (3.3.0, tested on one real 3-language project): anchor a right-aligned opening group
  (chip + headline + sub) at a right edge LEFT of the IG right-button column (≈ 945 px; English runs wider → ≈ 905 px),
  size the chip from its own text width, and mark every member `"layout": "fixed"` so auto_layout never splits the
  group. Give each language its own vertical rhythm (headline line count differs) instead of one shared y list.
- Long opening/closing subtitles: break into two lines at the clause boundary rather than shrinking the type.
- Width estimates (`design_kit.text_w`): CJK 1 em, Latin capitals/digits ≈ 0.66 em, lowercase ≈ 0.5 em. All-caps labels
  (STEP/GOAL, sign names) need the wider factor or they collide with the next label.
- Scrims instead of outlines: a gradient from the edge where the text sits keeps footage visible and text legible.

## 5. Editorial (magazine) patterns usable in vertical video
Kicker chip (brand/category) → headline → deck (one-line promise). Pull-quote for a single striking fact. Numbered
list card for steps. End card = masthead: wordmark, service line, place, one CTA. Consistent margins across the video.

## 6. Brand expression
Open: say WHAT the video solves for the traveller (e.g. "luggage storage in <area>" — service + place) within 3 s.
Close: brand end card (wordmark/logo, service, place, one CTA). Brand colour field + ink type reads as the brand.
Service facts (hours, price, terminals) only from the user (L1). Logo: use `Brand/` PNG when it exists (pending).

## 7. Checklist before install (director, by eye on the storyboard and later on the real export)
Reading order obvious in 1 s? · one focal point per frame? · yellow used as a signal only? · text off faces/signs/subject?
· margins consistent? · progress matches card and voice? · end card says brand + service + place + CTA?
· compare the real CapCut export with the storyboard (`analyze_reference.py` + frames_sheet) for effects and colour.

## 8. Learned on real renders (CapCut 9.5)
- 2026-12-01: every text inherited 078 (yellow + black outline) from the base draft → fixed in build.py; the storyboard
  now also shows effects named inside text styles.
- "ART Paper EN - Paper" renders as plain text with a thin outline — NOT a paper panel. Panels = design_kit graphics.
- Text shadow / text background plates via material fields: implemented, look UNVERIFIED until seen in an export.

## 9. Space
Empty space is judged, not filled by reflex: see `negative-space.md` (natural vs dead, density rhythm, fill vocabulary).
