# Area guides and city overviews — animated data maps

Three production modes share one engine:
- **Single branch** — the existing real-footage route video.
- **Area guide** — several branches around one station or district: which one from which exit, how far on foot.
- **City overview** — every branch of the city on one map, region by region.

None of them is a template. The storyboard of each video is chosen from its data, its footage and the goal. The tools
below make the facts and the pictures; the director decides the story.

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

## Story options (pick per video, see narrative.md)
- Hook:
  - the viewer's situation on real footage (a suitcase at the exit) with the real number ("86 m");
  - the count ("9 exits");
  - the answer first (the summary card, "screenshot this").
- Middle:
  - the walking area appears;
  - one leg per branch: the route draws as the camera moves (no empty camera moves), with a card for metres, minutes
    and hours, a storefront photo, then the match cut;
  - a branch without visuals gets a shorter leg.
- Payoff: the exit → branch table, held long enough to screenshot.
- End: brand, one real value line (price from the booking page with its date) and the CTA.

## QA
- `qa.py --spec` honours `max_sec` (default 35, at most 180) and the `design_overrides` reasons. For map shots,
  long continuous shots and open map are intentional (write the reason).
- Look at stills (`map_scene.stills`) before rendering, then at the motion preview strip. Run an independent review
  (critique.md) and keep v1 for a blind comparison.
