# Area data, maps and store visuals: the shared foundation of both modes

This is what Mode A (Route Guide) and Mode B (Area Discovery) share: verified branch facts, walking geometry, the
map engine and rights-aware storefront visuals. How each mode tells its story is in `modes.md`. The tools make the
facts and the pictures; the director decides the story.

## Facts first (L1, never overridden)
| What | Source | Evidence level |
|---|---|---|
| Which branches exist, names, addresses, hours | the brand's own booking page, read on the day (record the date) | CONFIRMED for that date |
| Branch coordinates | geocoder house-number match (Nominatim / OSM) and a cross-check | CONFIRMED-geocode; street-only match = INFERRED: keep off close-ups and routes |
| Exits, stations, streets | OpenStreetMap (Overpass) | CONFIRMED-map; elevators only where OSM maps them |
| Walking distance and minutes | shortest path on the OSM walking network (`geo.py`), 1.2 m/s with a suitcase | INFERRED until one route is checked against real footage |
| Storefront look | owned footage or a partner-licensed photo (`store_visuals.py`) | CONFIRMED by OCR of the sign |

- Never draw a route as a straight line, and never invent a branch, an exit, a turn or a minute.
- When two choices are within 30 m, show both ("8號出口 → A / C, both ~4 min").
- Hours change: always put the "as of" date or "check the booking page" on screen.
- Check one computed route against a real walk. Example: the OSM route from an exit was 86 m, and the footage took
  61 s. Agreement like this turns the method into evidence.

## Map data and credit
- OpenStreetMap data is under the ODbL. A rendered map is a Produced Work: every video that shows it carries
  "© OpenStreetMap contributors" (`map_scene.CREDIT`).
- `geo.py fetch … --city` covers the city scale (main roads, water, parks, subway lines with their own colours).
  The default profile covers an area (every street and building, a few km).
- Overpass and Nominatim are shared public servers. Make few requests, use a generic User-Agent, wait 1 s between
  geocoding calls and cache the results.
- Map platforms (Naver, Google, Kakao) and their street-level photos are **reference only**. Their terms do not allow
  embedding them in promotional videos, so never render their tiles or photos into a deliverable.

## Engine
- `geo.py` — fetch OSM data, build the walking network, find routes, and compute an exit × branch matrix (`best_per_origin`).
- `map_scene.py` — styled layers:
  - `base_layers` for streets and buildings;
  - `city_layers` for river, parks and subway lines;
  - `walkshed`, the honest walking area: street segments within N seconds, revealed outward;
  - camera keys and rendering.
- `bin/map_render` (Swift, CoreGraphics + AVFoundation) renders scene JSON to an H.264 MP4 (or stills for QA).
  - Layers: area, lines, glow (with `blob_px` it becomes a soft filled area), route (draw-on + walker), pin, badge
    (`dx`/`dy` nudge plus a leader line to the true spot), label, card, image (photo card with Ken Burns and `expand`
    to full frame), counter, circle, ring, rect, gradient.
  - Visibility: every layer has `in`/`out`/`fade`; `max_mpp`/`min_mpp` show detail only at the right zoom.
  - Camera: centre plus metres per pixel, with zoom interpolated in log space so a fly-out and fly-in reads as one gesture.
- The map MP4 goes into the CapCut draft as a video source. Headlines, the CTA and subtitles stay editable CapCut
  texts. Map labels and data cards are baked into the render, and are regenerated from data when facts change.

## Store visuals (`store_visuals.py`)
1. Vision OCR reads every sampled frame of owned footage. A frame qualifies only when the sign text matches the
   branch's names; fuzzy matching tolerates OCR confusions such as O/0 and cropped signs.
2. Score = sign height × sharpness percentile × steadiness. Pick the top frames at least 2 s apart, save full-resolution
   stills, and index them with source, time, rights, verification date and method.
3. Rights decide use:
   - `owned` and `partner-licensed`: publishable;
   - `brand-site`: confirm first;
   - `reference-only`: never embedded.
4. A branch without a usable asset keeps the map plus an information card. The video is still produced.
5. One strong fusion is the **match cut**: the photo card grows to full frame (`expand`), and the timeline cuts to
   the footage at that exact source time, so the map flows into the real street. Never generate or retouch a
   storefront, a sign or a street.

## Store Asset Library (`asset_library.py`) — every branch, persistent, incremental
One local library per brand (kept with the brand's private data, never in this repo). Each record keeps: content
hash, source file or URL, page URL, fetch time, rights, image size, sharpness, OCR, Vision labels, face count,
types (exterior / sign / entrance / interior / service), quality, privacy and near-duplicate link (dHash ≤ 5).
- `add <lib> <files|dirs> --branch B --origin O --rights R [--source-url U]` copies new files only (hash = identity).
- `manifest <lib> <manifest.json>` bulk-adds files with their source URLs (e.g. a brand-site harvest).
- `footage <lib> <video> <branch> --names-file names.json` extracts sign-verified keyframes from owned footage.
- `scan <lib>` (incremental; `--force` redoes all) runs `bin/image_scan` and classifies, dedupes, files by type.
- `report <lib> --db branches.json [--areas areas.json]` → `overview.html` (all branches, grouped by area) and
  `missing.md` (per branch: publishable count per type, brand-site photos still to confirm, gaps).
- `pick <lib> <branch> [--type sign]` ranks candidates. The index is a superset of the store_visuals index, so
  `area.json "visuals"` may point at the library directly; picking never returns duplicates, frames with faces,
  or anything not `owned` / `partner-licensed`.
How the picture is used is a design decision, not a slot: full-bleed photo, slow push-in, photo inside the map,
split map/photo, magazine layout, match cut into footage — choose what the story and the asset quality support
(a < 1080 px photo should not go full frame).
Third-party platform photos (map apps, review sites) are for location checks only and never enter the library as
publishable.

## Story options
- Mode B (Area Discovery): see `modes.md` for cover, area at a glance, branch profiles, the chooser and the end.
- Mode A (Route Guide) with a map: a short orientation shot (exit → branch, real metres), then the real walk. The
  match cut from the photo card into the footage at the storefront works well here.
- City overview (Mode B at city scale): the count, then region by region, each region's branches as pins with their
  names, then the end. Keep pins whose coordinates are only street-level off close-ups.

## QA
- `qa.py --spec` honours `max_sec` (default 35, at most 180) and the `design_overrides` reasons. For map shots,
  long continuous shots and open map are intentional (write the reason).
- Look at stills (`map_scene.stills`) before rendering, then at the motion preview strip. Run an independent review
  (critique.md) and keep v1 for a blind comparison.
