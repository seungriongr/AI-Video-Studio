# Regional evidence and measured narration

Use for Mode B regional comparisons, including branches near different stations. Mode A remains a separate filmed single-store route. `area_pipeline.py` wraps the existing area engine with evidence checks and additive production; it does not crawl websites, drive apps or export from CapCut.

## Research, service meaning and scope

Use the current host's read-only web/browser tools. Historical branch records are leads, not current evidence. Inspect official location cards in the requested service mode: a branch absent under Storage may appear under Airport Delivery. Match Naver Place by Korean name and street address, select the actual origin/destination and walking mode, and observe the result. A search URL, typed input or Place-card distance is not walking-navigation verification. Expand directions when turns/obstacles matter; never bypass login or CAPTCHA.

Save focused observations/screenshots, URLs, method, timezone-aware `checked_at` and actual `acquired_at`, with SHA256. Cached results keep their acquisition time. The default live-evidence limit is24hours, compared as instants across timezones. The gate checks record consistency, not source truth, ownership or whether a walk was filmed.

Keep Naver route distance/time, OSM geometry/estimates and filmed elapsed time separate. Show OSM attribution and estimate wording. Never attach provider distances to a different geometry or draw an unverified interstore walk. Explain geographic inclusion/exclusion; a broad nearby filter need not describe one walkable station cluster.

`service` is `storage` (default) or `airport_delivery`. Explicit `supports_storage:false` blocks a storage guide. Delivery requires `supports_delivery:true` in both current DB and official observation. Compare delivery partners by itinerary/handover location, not an earliest-opening/latest-closing storage chooser.

Storage windows, shop business hours, delivery handover deadlines and airport collection windows are distinct facts. When the user requests shop hours, set `show_official_business_hours:true` only with `official_fields.hours_scope:shop_business_hours` and `hours_source` equal to the branch's official source ID. DB values must match. The generated official-shop-hours row remains separate from a booking-page cutoff note. Never infer price, flight eligibility or a delivery deadline from shop hours. Prefer current official observations over stale translated fields or third-party business hours, retaining discrepancies.

For delivery, each language pack adds `handover_note` and `service_note`: a booking confirmation prompt and a clear delivery-versus-local-storage distinction. Omit unknown numeric claims.

## Multiple stations

Optional `station_contexts` entries contain `{station:{osm_node,name:{TW,JA,EN}},branch_ids:[...],verified_access_exit:"..."}`. Cover each configured branch exactly once. Each keeps its own station and Naver-checked access exit; overview zoom expands to include the points. A selected access exit is not a global-shortest-route claim. Station-context maps key each exit by number plus station identity; equal-number exits remain separate points with their own branch/card station names. Printed exit numbers remain unchanged.

## Storefront photos

Use owned/partner-licensed visuals, or an explicit map-only fallback. Public visibility is not publication permission. Existing user authorization for official photos in this project remains valid; do not ask again or extend it to unrelated projects. Naver review/road-view images remain reference-only.

An authorized brand-site asset supplements the usual `branch`, `file`, `rights` and `uses:["photo_card"]` with:

```json
{"source_kind":"brand-site","source_url":"https://example.test/photo",
 "source_page":"https://example.test/locations","sha256":"<actual local SHA256>",
 "authorization":{"scope":"<specific project>","basis":"<actual authorization>"},
 "width":600,"height":338,"preserve_full_storefront":true}
```

`partner-licensed` denotes authorized use, not ownership; retain source classification and basis. The gate rejects missing authorization, changed images or missing publishable files. Preserve the complete sign/door and original ratio; small images belong in cards, not portrait full-frame crops or AI-invented detail. A photo does not prove a current counter, actual entry or continuous filmed walk. Photo cards account for additional service/address rows and stop before overflowing the footer. Review moving frames: exit badge nudges can overlap brand tabs even if road lines fit.

## Evidence contract

Add `evidence` to the normal area config. Its JSON contains:

- `sources`: `{id,kind,artifact,sha256,url,checked_at,acquired_at,method}`, with current kinds `official_live` and `naver_live`.
- `branches`: each configured ID, `identity:matched_name_and_address`, `official_source`, `naver_source`, `official_fields` (`addr,hours,status`, service flags and optional shop-hours scope), and `naver_walk:{exit,mode:walk,metres,minutes}`.
- Each branch supplies `footage_verification` (`none`, `storefront`, `storefront_and_entry`) and `footage_note`. No licensed visual requires `visual_fallback_reason`.
- `scope_note` explains regional membership; `map_estimate_policy` separates providers and estimates.

Use actual observations, not generated examples. Config/data/asset/artifact paths are relative to the area config's directory unless absolute or `~`-prefixed. Keep branch data, photos, voices, tokens and machine config outside this repository.

## Build and review

```bash
S=skills/video-director
python3 -I "$S/scripts/area_pipeline.py" gate <area.json> <project>
python3 -I "$S/scripts/area_pipeline.py" stills <area.json> <project> --tag probe1
python3 -I "$S/scripts/area_pipeline.py" produce <area.json> <project> --tag v1
```

`--engine` optionally selects a compatible engine root; default is this skill. Distinct tags preserve existing facts, scenes, maps, specs, probes and drafts. Destination comes from `studio_config.py` or explicit project `drafts`, not a personal test folder. This short-guide adapter supports TW/JA/EN and caps output at35seconds. Without voice it uses `picture_timing` or standard sections and reports a picture-review draft, not a narrated final.

Review baked map/card words as well as editable texts. Preserve the selected editorial style, brand accent, hierarchy and meaningful map whitespace; do not import another video's four-sided walking frame or stair arrows automatically. Shorten titles rather than shrinking everything. Maps/photos/cards are baked into the rendered source; titles/captions remain native text. Do not claim every map label is individually editable in CapCut.

## Real narration

Follow `video-voiceover` and the current host API. Inspect existing app access; never silently expand OS permissions. New TTS projects only, with the profile's selected voice. Check current quota/price before generation; use existing free quota only when authorized, never buy more or sign in automatically. Export WAV+SRT, not a final Vrew video.

Independently review localized facts before TTS. Name an airport explicitly when the city name would be ambiguous. Phonetic spellings can prevent place-name errors; preserve the mapping. Text/SRT matches do not establish subjective pronunciation quality.

Use `srt_split.py` → `voice_timing.py --rows-out` → `voice_fit.py` → `voice_timing.py --place`. Check character-estimated boundaries inside merged cues against real pauses or exported word times before changing branch cards. Never speed up a long take; shorten/regenerate or add documented reading holds when still within35seconds.

Supply per-language `voice_inputs:{TW:{audio,timing,plan,srt},JA:{...},EN:{...}}`. The gate requires complete files, ordered timing and exact plan/SRT words; native probing rejects silent/unreadable results before expensive rendering. Each map follows that language's measured clock. Input hashes, fitted gain and continuous per-line voice placement are recorded. A decoder returning−120dB/no segments is not a usable take: independently decode and inspect execution context, without changing system security settings.

Give captions a real band. Moving them below a tall card can enter social-app UI. After semantic review, `deduplicate_branch_subtitles:true` may omit facts already fully visible in the same card, and `deduplicate_cover_subtitle:true` may use the opening title instead. Never omit information absent from the card/title. `voice_subtitle_y` positions remaining captions; `subtitle_linebreaks` supplies per-language exact-text newlines and rejects changes beyond newlines. Preserve compound words. If verbatim captions are required, redesign the card before rendering. Report intentional omissions rather than claiming every spoken sentence has a separate caption.

## Install/export boundaries

Default to test drafts while improving the Skill or when homepage installation is deferred. Do not ask to quit CapCut in that scope. Later export requests require checking current app state and whether the chosen drafts are installed. Preserve prior no-homepage instructions: if missing installation or normal quit still lacks authorization, present concrete completed draft names and request only that remaining permission, explaining why. Reuse authorization already given; never force quit, pay, publish or change system permissions automatically.

The installer refuses running **and unknown** process status, adds only new directories, proves existing files unchanged and never quits the app. A studio preview is not a CapCut export. Report source research, photo/footage identity, OSM estimates, structure/QA, approximate motion+sound, subjective listening, CapCut playback and final export separately. Keep warnings visible, including intentional caption deduplication and heuristic subtitle-track mismatches. QA0FAIL does not establish visual quality or actual export.


## Provider routes, service windows and landmarks

Use `map_route_policy: observed_labels_no_geometry` when publishing observed Naver walking values without a licensed matching route geometry. This removes OSM routes/glows/walksheds, labels the exact verified exit and Naver distance/time on each card, and identifies providers separately. Material OSM/Naver disagreement stops default route rendering; investigate identity and coordinates first. A matching street number alone does not prove a POI: verify name, full address and point against the current vendor/official map. A building centroid is not a surveyed entrance. Never attach Naver numbers to an unrelated OSM line.

Multi-station storage choosers retain data-derived official service windows, including tied early/late choices; delivery deadlines remain separate. Reserve a caption band and refuse overflowing cards instead of reducing every font. Third-party shop hours never override BeeLiber storage hours.

Optional `landmarks` entries: `{id,kind:hotel|mall|attraction,osm_type:node|way,osm_id,name:{TW,JA,EN},priority,visible:[overview,chooser]}`. Set `landmark_limit` (default3, max5). Evidence adds `landmarks:[{id,identity:matched_name_and_address,name_ko,address,source,osm_name_aliases:[]}]`; each source is `kind:landmark_live` with the standard current URL/artifact/hash/timestamps. Match current official name/address and a named complete OSM feature; retain any street-tag discrepancy. Do not guess geometry from an image or search snippet. Blue-gray secondary labels distinguish hotels/malls from green exits and yellow BeeLiber branches: they do not imply partnership. The renderer prioritizes labels, avoids primary markers and logs crowded omissions in `scene.landmark_review`. Review moving frames and all languages; automatic placement remains heuristic. Keep landmark names compact and leave map whitespace. Never download or reproduce Naver map tiles.

## Source-anchored voice alignment

For merged exported cues, prefer `vrew_align.py project.vrew raw.srt rows.json audio.wav NEW.rows.srt`. It requires exact normalized text across the script, raw SRT and exported word timeline; boundaries within merged cues require a nearby real decoded pause. It refuses inside-word guesses, missing pauses, silent audio and existing outputs. Tool word clocks plus audio pauses are evidence, not independent ASR or subjective pronunciation review. Preserve raw cue boundaries when already exact. Unsupported timelines/playback edits require manual review.

Feed the new rows through `voice_timing.py --rows-out` and normal `voice_fit.py` / placement. Use `require_voice_alignment:true` and add each language's `voice_inputs.alignment` pointing to the new `.alignment.json` receipt. The gate checks original project/audio/script/SRT hashes, aligned output and measured source spans after reading holds. Preserve raw exports and old versions. Listen to each finished voice preview before claiming pronunciation quality; do not stretch speech or spend new TTS quota to repair visual timing.


## Regional comparison field lessons

Mode B remains an editorial area guide. Keep Mode A's filmed-walk builder, frame/arrows, templates and data independent; a regional layout correction does not migrate or modify Mode A. Use distinct additive tags and preserve the chosen reference grammar.

Station plus exit is the map identity. `station_contexts` uses separate `exit_key` values even when two stations both have Exit3; `near_exit` and published/provider numbers remain3. Never merge their coordinates or group them as one shared exit. Branch cards must name their station; inspect overview, branch close-ups and chooser screenshots as well as facts JSON.

Compare like with like: Naver Place proximity is not walking navigation, and a partner's promotional walking time is not the current selected route. Record the actual selected origin, destination, mode, distance, time and obstacles after the route has calculated. Use the selected walking result on cards. For example, a vendor's3minutes and navigation's5minutes can share290m; retain the discrepancy instead of rounding down. No fixed branch facts or old coordinates should be reused on a new run. Match exact name, full address and point, with phone where available; street-only inferred positions need uncertainty treatment.

Record stairs/underpasses/crossings in the source observation. A route with stairs is not a step-free suitcase route. Optional `route_access_note:{TW:"…",JA:"…",EN:"…"}` adds a reviewed localized overview warning; supply only requested languages and facts supported by the current navigation record. This warning is not an accessibility certification.

The multi-station chooser reframes its branch/exit anchors into the map area above the actual card and reserves a header column inside the card for the save prompt. Review moving frames: label footprints, nudges and landmarks can still collide even when anchors fit. Move secondary labels or omit them rather than hiding a store/exit or shrinking everything. The live three-store test caught a save badge on top of an exit and a white card covering a branch despite QA0FAIL; such overlaps block a finished label.

Hours compare official storage-service windows; tied earliest opening stays tied, latest collection is separate. Keep this meaningful comparison visible while narrating it. Do not infer delivery cutoffs from these hours. A new test may use only TW; never generate other languages or spend quota merely because three are supported.

Keep small official photos complete in their cards, with original/hash/authorization; their detail is not suitable for invented close-ups. Shorten repeated region names in endings (for example a compact save-map line plus booking CTA) instead of squeezing type. Follow measured voice with reading holds, preserve raw WAV/SRT/project and exact word/pause alignment, and do not regenerate speech solely to repair a visual hold. Report approximate preview, actual listening and native CapCut export separately. No-homepage tests do not require quitting CapCut. Do not upload source photos, voice, private paths or the approved reference video to the Skill repository.

Dense primary branch pairs closer than100 screen pixels are recorded in `scene.comparison_review` and the build receipt `layout_review`. This is a review warning, not an automatic collision solver; distant stations plus nearby branches may need a larger view or a split comparison. Preserve every branch and resolve visible overlaps before claiming finished approval.
