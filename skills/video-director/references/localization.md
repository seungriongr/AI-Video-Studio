# Three-language localisation (default deliverable: 繁中 zh-TW + 日本語 ja + English en, each ≤ 35 s)

Brand stays identical across languages: same footage, structure, colours (#FFC700), title 花字 family, arrow logic.
Language may change: wording, line breaks, hook angle, subtitle length, number of lines, voice pace.

| | zh-TW | ja | en |
|---|---|---|---|
| Font (CapCut built-in) | zh-hant.ttf | ja.ttf | en.ttf (Metropolis; no arrow glyphs → fallback) |
| Reading speed (qa.py) | 6 chars/s | 8 chars/s | 15 chars/s |
| Speaking speed (voice_script.py) | 6.5 chars/s | 8.5 chars/s | 3.0 words/s (brisk; user 2026-12-01: slower felt sluggish) |
| Max line | ~12 chars | ~14 chars | ~20 chars / 4–6 words |
| Tone | 口語、親切，用「你」；台灣用語（捷運/出口/過馬路） | です・ます, short noun-ending lines (〜へ / 到着！) | imperative, short ("Turn left") |
| Hook habit | question or pain point (退房後行李怎麼辦？) | クイズ / 問いかけ (何番出口？) | number promise ("5 landmarks") or direct ("Exit 9 to here") |
| Punctuation | full-width ，！？ | 、。！？ | ASCII; subtitles drop the final period |
| Sign names | keep as written on the sign (POP MART, 7-Eleven, The Coffee Bean) in every language |
| CTA | 先收藏起來 / 私訊我們 | 保存してね / DMで | Save this / DM us |

Rules
- Write each language natively, not as a translation; meaning and facts must match across the three.
- If a language needs more time, shorten the text — never extend the video past 35 s.
- Title must match the picture under it (QA caught "EXIT 9" over the destination shot).
- Voice: Vrew 애덤 for all three languages (user, 2026-12-01).


## Voice (2026-12-01)
Vrew voice **애덤** for zh-TW, ja and en (user's choice). Check zh-TW/JA pronunciation of 애덤 on the first real run.

## 3.3.0 real voices, three languages
- One narration per language, each fitted with its real length: real TTS lengths differ a lot (≈ 28 s ja, ≈ 28 s zh-TW,
  ≈ 22 s en for the same 14 lines). Plan the closing line short; the longest language decides.
- Vrew's SRT never has one cue per script row → `srt_split.py` before `voice_fit.py --srt` (docs/VREW_AUTOMATION.md).
- English layout runs wider than CJK at the same size: check all-caps labels and right-aligned groups per language.
