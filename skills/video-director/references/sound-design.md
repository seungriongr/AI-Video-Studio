# Sound direction

Plan sound with the narrative. Route guides prioritize clear directions; service stories may use real ambient luggage/door/transport sounds when safe; cinematic videos benefit from intentional dynamics. Keep voice, BGM and effects separable/editable when available. The builder supports source volume, one music track and one SFX track (`spec.sfx`, below). Without a licensed track or audio template, leave music absent and report the limitation.

Record asset source, license/usage confirmation, music intent, desired cut beats, source ambience decision and narrator voice per language. Voice clarity outranks music loudness; avoid clipping, abrupt cuts and excessive effects. Use a lower music level beneath narration and verify audibly on the actual export; numerical mix settings are not proof of loudness. Do not use a reference video's music unless usage rights are verified. Avoid private conversations. Verify pronunciation of real shop names, especially Korean/English names in zh-TW and ja.

## Sound effects (`sfx.py`, `spec.sfx`)
`sfx.py make <dir>` synthesizes an original UI sheet (pop, tick, whoosh, chime; 48 kHz, licence "original") and its
manifest. `sfx.hits(manifest, [(name, at_s)], volume)` returns the spec block; a whoosh is placed so it ENDS on its
cut. One editable audio track named "sfx", one segment per hit. QA: SFX volume ≤ 0.4 under voice, licence read from
the manifest next to the file; files without a licence are refused. Use few, meaningful cues (a pin lands, a card
turns, the cut into real footage, the end card) — sound effects support the information, they are not decoration.
Mode B: `area.json "sound": {"sfx": "<manifest>", "sfx_volume": 0.3, "cues": ["pop","tick","whoosh","chime"]}`.
