# Aesthetic and creative critique

Technical QA says a cut has no errors. It does not say the cut is good. This review asks whether a viewer would *feel* something, *understand* it and *remember* it.
Run it after QA passes, on the motion preview (`preview.py`) and on real frames, and run it again on a real export when one exists.

## Who reviews
- Use a reviewer that did not plan the cut: a fresh agent, or a second pass in which the plan is not treated as evidence.
- Give the reviewer the picture, the sound and the goal. Do not give it the plan's reasoning. A reviewer that has read why each choice was made will defend those choices instead of seeing them.
- For old-vs-new comparisons use `bench.py`. The reviewer sees only X and Y, and finds out which one is new after giving a verdict.
- **Give the reviewer the brand's approved taste rules** (`<profile>/feedback.md`). They outrank the generic heuristics below. Without them, a reviewer applies a general short-video formula: in the first real test, two AI reviewers preferred a "cold open on the gag" rebuild, while the owner preferred the original for its destination-first opening, its full navigation and its labelled replay.
- The user's verdict decides. When the AI reviewer and the user disagree, ask the user why, record the answer as a taste rule (`learning.md`), and treat the AI critique as uncalibrated until it agrees with the user on a later comparison.

## How to look
Watch the preview once without stopping, like a viewer would. Write down where your attention dropped and where it came back. Only after that, step through it frame by frame.

| Moment | Questions |
|---|---|
| First 1–3 s | What makes a scrolling thumb stop: motion, a face, a question, an odd image, a promise? Does the first frame already read as a still image? |
| Each cut | Does the cut happen on an action or a change, or only because time ran out? Does the next shot answer something the last one asked? |
| Peak moment (gag, reveal, arrival) | Is there a set-up and a release? Does the moment get room: a pause in the voice, a held frame, a change in sound? |
| Text | Is there one thing to read at a time? Is it on screen long enough to read twice? Does each line say something the picture cannot? |
| Ending | Does it leave an image or a feeling, or does it simply stop? Is the action we want from the viewer clear without shouting? |

## Six ways a cut fails (find them by name)
| Failure | What it looks like | Usual remedy |
|---|---|---|
| **Bland** (平庸) | Correct but forgettable: generic opening, every shot the same weight, no point of view | Find the one true, specific thing in this footage (this rain, this suitcase, this sign) and build around it |
| **Monotonous** (单调) | The same shot length, text position, voice energy and music level from start to end | Vary the density: let busy passages alternate with calm ones, and give the peak moment its own speed or silence |
| **Cheap** (廉价) | Default fonts and effects, clashing colours, stickers used as filler, jittery text, rough audio cuts | Do fewer things with care: one type family, a planned colour role for each element, clean entrances and exits |
| **Templated** (模板化) | The structure or graphics would fit any shop, any city, any day | Let the footage decide the form; reuse a design only if it still fits this video, and say why |
| **Over-decorated** (过度装饰) | Effects that carry no information or feeling; three things moving at once | Remove until something is missing, then put back only that one thing |
| **Emotionless** (缺乏情绪) | Information is delivered, but nothing makes the viewer smile, relax or look forward to it | Pick the single emotion this video should leave behind, and give the picture, voice and sound one moment that delivers it |

## Signs of machine-made video
Some patterns make a cut feel automatic:
- every text line enters with the same animation;
- the voice never pauses;
- a caption repeats exactly what the voice says;
- motion is applied evenly to everything;
- graphics are centred and symmetrical in every shot;
- the end card appears without any transition into it;
- there are no surprises in the timing.

When you see one, name it and propose the human alternative: an uneven rhythm with a reason behind it, a pause, a cut that comes early or late on purpose.

## What to write
For each finding:
- the timestamp;
- what is seen or heard;
- which failure it is;
- **a better solution, concrete enough to build.**

A finding without a better solution is only a complaint. End the review with the **three changes that would raise the cut the most**, in order.

Optional scores, 1–5 each, each with one sentence of reason: hook, rhythm, emotion, clarity, craft, distinctiveness. The scores support the verdict; they are not the verdict.

## Exploring alternatives
For key moments (the opening, the peak and the ending), make 2–3 materially different versions as real renders: preview frames or short motion previews. Do not only describe alternatives in plan.md. Compare them side by side and keep the one that works on screen.
