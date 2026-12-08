# Commercial narrative

A route video is not only directions. It answers a traveller's question: *"I'm carrying all this; where can I put it down, and is it worth the detour?"* The route is the proof that we're easy to reach. The story is the relief of no longer carrying the weight.

None of the structures below is a template. Pick, combine or break them, depending on the footage, the goal and what actually works on screen.

## The traveller's arc
Build from the beats that the footage can really show:

| Beat | What it does | Typical evidence in footage |
|---|---|---|
| **Pain** | The weight: rain, stairs, crowds, a suitcase that won't cooperate, check-in that is hours away | A suitcase on steps, wet streets, a tired walk, a fall |
| **Promise** | One clear offer: "3 minutes from Exit 3, leave it here" | The shop sign, a real number |
| **Route** | It is easy: only the decision points, at the speed of confidence | Exit, turns and landmarks, sped-up connecting walks |
| **Arrival** | "Here": unambiguous recognition of the door | The sign and the entrance, held long enough to remember |
| **Service** | Proof that the promise is real: handing the bag over, a tag, a shelf, a smile | Handover, counter, storage, staff (with consent) |
| **Relief** | The emotional pay-off: hands free, the trip starts | Walking away light, coffee, a street with no suitcase |
| **Brand / save** | Something worth keeping: a summary card, the hours, a name | A card the viewer can screenshot, the end card |

Notes on the arc:
- **Pain and relief are where emotion lives.** Navigation alone leaves the viewer informed, not moved.
- If the footage has no relief shot, say so in plan.md and ask for one next time; do not fake it.
- A **gag** can carry the pain beat (a suitcase that falls over *is* the problem we solve). It lands hardest when the ending answers it.

## Openings that work for this kind of video (choose per footage)
- **Destination first:** the shop in frame plus the promise. The viewer knows where the video goes, which suits saving.
- **Pain first:** the struggle, then "there's an easier way". This hooks people who recognise the problem.
- **Proof first:** a number or a result ("57 seconds from the exit"). It invites people to check the claim.
- **Character first:** a point of view (the traveller, the suitcase) that makes the journey a small story.

## Information that is also design
Some graphics are worth their space because they carry evidence:
- **Real walking time:** a clock that runs in real seconds while the footage is sped up (`design_kit.walk_clock` + `timer_badge`).
  - Use it only on one continuous take, from a start the viewer can see (stepping out of the exit) to the door.
  - It never runs backwards, and a replay pauses it.
  - The number counts as CONFIRMED only from footage. Never round it down to sound better.
- **Step counter, landmark chips and arrows at decision points:** they show what to do now.
- **A summary card** worth a screenshot.

These are options, not obligations. Leave out anything the footage or the goal does not need.

## Shot-level intent
Write the intention per shot in the spec (`beat`, `intent`, `design`; see `scripts/shots.py`), for example:
- **intent:** "The viewer feels the rain and the weight; the suitcase is the main character here."
- **design:** "Hold the sign uncovered; the yellow umbrella is the only accent; no text above the waist line."

The critique then judges each shot against its own intent. Feedback can point at a second, and a redo can stay local.

## Local redo
To fix one shot, change only that shot and prove it:
1. Run `shots.py diff old.json new.json --only <ids>`. It fails if anything outside the redo changed.
2. Add `--before <old draft> --after <new draft>` for a before/after sheet of exactly the changed shots.

Keep what already works. A fix that breaks a good shot is not a fix.

## Self-check questions
- What does the viewer *feel* at the end, and which shot earns it?
- Is the service ever shown, or only implied?
- Would a viewer who cannot hear the sound still get the promise and the route?
- Does every number on screen come from the footage or the owner?
