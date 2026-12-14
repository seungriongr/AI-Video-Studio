# Two production modes

These are two independent products. They share one foundation, but each has its own creative logic and its own
quality bar. Never merge them into one video, and never force one mode's structure onto the other.

| | Mode A — Route Guide | Mode B — Area Discovery |
|---|---|---|
| Purpose | help someone who already chose a branch get there | help someone who hasn't chosen see the whole area and pick |
| Unit | one branch | one area (Hongdae, Anguk, Myeongdong, Dongdaemun, Gangnam…) or a whole city |
| Core material | real walking footage | verified data, map, owned storefront photos, short real clips |
| Viewer's question | "How do I get there?" | "What is there, and which one is for me?" |
| Form | series, standardised, recognisable | editorial: city guide, travel magazine, info graphics |
| Goal | serve customers | reach new people, brand, saves and shares, bookings |
| Length | as long as the route needs | as long as the area's content deserves |

## Shared foundation (build once, use in both)
- Branch database and evidence rules: `area-guide.md` "Facts first". Only verifiable facts reach the screen.
- Geo intelligence: `geo.py` (OSM walking network, routes, nearest branch per exit).
- Store Visual Intelligence: `store_visuals.py`. Only owned or licensed images go into a video.
- Brand assets, the three-language system, `map_scene.py` + `bin/map_render`, the CapCut builder, `qa.py`.
- Precision Review Studio (`review-studio.md`). It is optional and works for both modes.

## Mode A — Route Guide
The existing production flow: footage analysis, cut, route arrows, landmarks, subtitles, voice, brand cover and end
card. It is kept as it is. A map can appear as a short orientation shot, but the real walk is the story.

For overbright HDR route footage, use [source-level HDR to SDR preparation](hdr-sdr.md) before brand/text compositing; do not apply it to Mode B maps.

Mode A quality bar:
- the route is correct and unambiguous;
- every turn is backed by footage;
- arrows match the real direction;
- the series looks consistent.

## Mode B — Area Discovery
An editorial page that moves. It is not a sequence of walk-throughs. The director chooses the structure from the
area's character, the number of branches, the visuals available, the audience and the platform.

Possible building blocks (choose; none is required, the order is free):
- **Cover:** a real storefront or street photo with an editorial title. Say what the page is and why to save it.
- **Area at a glance:** every valid branch as a pin, with the station and its exits and the walking coverage.
- **Branch profiles:** for each branch, a real photo (or an info card if there is no licensed photo), the name,
  partner, Korean address (for searching in map apps), hours with an "as of" date, the nearest exit with the real
  walking distance, and the services. Show a short static line from the exit, not the walk.
- **Chooser:** "Which one is for you?", derived from data (opening hours, nearest exit, itinerary). The script
  recomputes every claim and stops the build if the data disagrees (a `check_facts()` step in the generator).
- **Comparison or info graphics:** hours bars, distance rings, exit table.
- **Real clips:** short owned clips for atmosphere or recognition, never a full route.
- **End:** a save/share prompt, the brand, one real value line (price with its date), and the booking CTA.

Mode B quality bar (the independent review scores these):
1. **Information value:** after one view, can a tourist name the branches, where they are and which one suits them?
2. **Save/share value:** is there one frame worth screenshotting (map and chooser), and is it readable while paused?
3. **Editorial quality:** does it feel like a city guide or magazine page (hierarchy, typography, rhythm), not a
   navigation video?
4. **Brand:** does the brand read as the convenient choice for the whole area, with a clear booking path?
5. **Truth:** every fact is traceable (`area-guide.md`), every image is owned or licensed, and the date is on screen.

Mode B anti-patterns:
- playing each branch's full route one after another;
- empty camera moves;
- a card without a source;
- stock or AI storefronts;
- hiding a branch because it has no photo (show the info card instead).

### Mode B production chain (voice-driven, verified on a three-language area page)
Mode B has no fixed length, so the real voice sets the rhythm — never a sped-up voice, never a voice squeezed into
fixed sections:
1. **Facts + design first** — the area generator (map scene + spec) with a `check_facts()` step; sections are named
   blocks (cover, overview, one per branch, chooser, end), so their start times are parameters, not constants.
2. **Narration** — one line per section (`narration.json`, `shots: [k, k]`), the words the viewer also reads.
3. **Voice** — TTS (e.g. Vrew) of the whole narration as one take; export WAV + SRT. `srt_split.py` → one cue per row.
4. **`voice_timing.py`** — section starts = first line of each section − `lead` (0.15 s); the cover lasts at least
   `--first-min` (2.4 s: the title must be readable, the voice may carry over); end = last word + `--tail` (0.9 s);
   fails above `--max-sec`. `--rows-out` writes the measured rows as voice_fit's plan (each row's window ends with its
   section) and merges rows shorter than 0.9 s / 3 characters ("B、", "A,") into a neighbour of the same line.
5. **Re-render the map/scene with those section times**, write the spec (add `"subtitle_style"`, see below).
6. **`voice_fit.py --srt <rows>.srt`** → subtitles timed on the voice (texts with `"layout": "fixed"` are titles and
   are never used as subtitles, even when the voice says the same words).
7. **`voice_timing.py --place`** → one continuous voice clip per narration line at its true time (sections were cut
   from the same clock: natural pauses kept, no cut inside a word); subtitles take the spec's `subtitle_style`
   (`by_time` windows: white + stroke on a photo, ink on a light map); a subtitle repeating a fixed title shown at the
   same time is dropped; pauses < 0.8 s are bridged; the last subtitle of a clip stays until the clip ends.
8. Voice volume comes from the measured take (`voice_fit.auto_gain`: voiced RMS → −16 dBFS, mixed peak ≤ −1.5 dBFS) → build → check → qa (judges the mixed level) → storyboard by eye → full render.

### One generic generator for every area (`area_guide.py`) — no per-area code
An area is data, not a script: `area.json` (station OSM node, branch ids, names per language, `street` for an
INFERRED coordinate) + a brand **area pack** (wording templates with `{placeholders}`, kept with the brand profile;
see `examples/area.example.json`, `examples/area_pack.example.json`). Everything shown or spoken is computed:
exits from OSM, walks on the street network, hours from the branch database (unknown wording fails, never guessed),
photos only from the owned-visuals index (no photo → info card; no owned photo at all → map cover).
- `area_guide.py run <area.json> <project> --tag T [--voice VT] [--lang L] [--preview]` runs the whole chain above
  (facts → texts → [TTS by the user's tool] → srt_split → voice_timing → scene → voice_fit → place → build → check →
  qa); every step is timed into `<project>/area/metrics.jsonl`; `--voice` reuses an earlier take; specs are never
  overwritten (new tag per rebuild).
- Evidence: `area/facts.md` lists every coordinate, exit and walk with its source; an INFERRED branch is measured to
  every node of its named street and shown as a range ("6–7 min", "452–535 m") when the street gives different values.
- Generic layout rules learned on real areas: titles shrink to fit 740 px (clear of the IG right buttons), the
  station label takes the side farthest from exit badges and pins, a subtitle that nearly repeats the cover title
  (≥ 80 % similar) is dropped, the exit table is hidden when every exit leads to the same branch.
- From the first independent review of a generated area (6.5/10; all fixes generic): the cover title sits in ink on a
  brand-colour plate (a dark veil alone read thin and grey) with a concrete promise ("Nearest spot: 1 min from Exit 3",
  `{best_*}` placeholders); cover pins carry names; a street-level position gets a slow halo ("around here", not a
  door); subtitles are whole sentences (commas split only past two lines, very short sentences join a neighbour); no
  subtitles over the end card; chooser rows 46/42 px; every on-screen fact (address, partner, price) has a row in
  `facts.md`. Voice-derived files of a reused take carry the build tag (`<L>_<voice>.<tag>.timing.json`).

Layout grid used on 1080×1920 Mode B pages (Instagram bottom UI = bottom 20 %, from 1536 px):
caption band centred at ~1465 px; branch cards end by ~1400 px; the chooser card sits above the band;
legends and notes stay out of the band. Subtitles are information here — keep them out of cards and the map focus.

## Choosing the mode
- The user gives footage of one walk → Mode A.
- The user names an area or city, or asks "which branches / which one" → Mode B.
- Both requested → two separate videos that may link to each other. One video never does both jobs.
