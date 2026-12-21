# Finding dead time in head-worn camera footage

**Summary.** `deadtime` uses classical signals to find head-worn footage with the camera put down, covered or frozen. It asks whether the background moves, since a worn camera sways even with a steady head. On 106 later clips (98.3 h), which guided two fixes, it finds 99.33% of dead seconds and flags 0.44% of active ones. On development clips it runs at 30 times realtime on one CPU core.

## 1. Problem

Dead time is 10 s or more of a camera put down (`still_dead`), covered (`black`) or frozen (`frozen`). Missing it is worse than a false flag, and the tool must run at 10 times realtime on a CPU. Recall is the share of dead seconds flagged, and the active false-positive rate (FPR) that of active seconds.

## 2. Approach

Each kind of dead time looks different and gets its own rule on two grey frames a second; labels come last. An early design taking moving cells for hands failed: bystanders and light leaks move too.

**Camera put down (`still_dead`).** A put-down camera is still, while a worn one nearly always sways, even with a steady head (Figure 1). The tool compares each frame with those 5 s before and after on an 8 by 6 grid, after removing overall brightness shifts and cells blown out to white, and takes the median cell's change. Head sway shifts every cell, while a bystander, a working hand or the burned-in clock covers under half, so the median ignores them. The smaller comparison stops a put-down or pick-up from marking the 5 s beside it as moving. Over 5 s the median cell typically changes by 3 to 34 grey levels in steady-head work, and 0.2 to 2.0 in still or covered footage.

<figure>
<img src="docs/figures/background-change.svg" alt="Background change over one development clip, with the labelled stretches shaded and the thresholds at 1.0 and 10 drawn.">
<figcaption><strong>Figure 1.</strong> Background change in development clip <code>clip_018.mp4</code>. Blue is labelled dead, grey is steady-head work.</figcaption>
</figure>

Sensor noise alone moves the median cell 0.13 to 0.93 over 0.5 s, so below 1.0 the camera is still. From 10 it moves. In between, the tool tracks up to 200 points over the 5 s before and after, and calls the camera still if over 80% moved under half a pixel, since sway moves nearly every point and a hand few. Flicker and shadows scale brightness rather than shift it, so a second comparison matches light levels; either can call it still. With 20% flicker on real clips, this raised recall from 0% to 95%.

**Camera covered or in a bag (`black`).** The picture is dark, with no detail, but a bag sways and a covered lens can show grain or light leaks, which the still test misses. One moving bag changed by 9.8, like steady-head work, but had almost no texture (local contrast). A sample is dead if its median texture over about 10 s is below 0.7 at a brightness below 60. Both use the median cell, which a leak over less than half the picture leaves low, and synthetic 4% and 10% leaks were flagged. Grain is random and does not build up like motion, so a 5 s change below 4 and under 1.15 times the 0.5 s change is dead.

**Frozen picture (`frozen`).** The recording repeats one frame, so not even noise changes. A 5 s median frame-to-frame change under 0.02 is frozen, a line between 0.001 in synthetic freezes and 0.072 in the quietest still footage. A gap with no new frame is frozen only after 2 s, so 1 fps footage is not.

**From samples to intervals.** These rules miss a dead stretch's edges, as the camera settles or a hand reaches in; on new clips, no rule fired on 91% of the first version's misses. A sample is calm if dead or changing by under 3.0, and a calm run with at least 8 s of still or frozen samples becomes dead. The tool joins gaps up to 2 s, drops pieces under 8 s, joins pieces within 10 s so a nudged camera gives one interval, and adds 1 s at each end, where most misses lay, so every interval lasts 10 s or more. Each sample is labelled, whatever rule found it: `black` if its 30 s median brightness is under 70 and texture under 1.0, else `frozen` if frozen, else `still_dead`. An interval splits into rows where labels last 10 s or more.

<figure>
<img src="docs/figures/pipeline.svg" alt="Pipeline: decode, then one rule for each kind of dead time, then grow and join, then labelled intervals.">
<figcaption><strong>Figure 2.</strong> The pipeline. Each kind of dead time has its own rule, and the label is set after joining.</figcaption>
</figure>

## 3. Results

I froze a first version on 32 development clips (5.07 h). On 106 new clips (98.3 h) it cut dead stretches short and named dim put-down scenes `black`, fixed above. I chose both fixes after seeing these clips, so they are not a clean test. The final version misses fewer there and names 96.64% of found dead seconds right, not 85.24%, but flags 61 s more steady-head work on development clips.

**Table 1.** Scores per second. Precision is the share of flagged seconds that are dead.

| | Development, first | Development, final | New clips, first | New clips, final |
|---|--:|--:|--:|--:|
| Recall (dead seconds missed) | 99.85% (9 s) | 99.87% (8 s) | 98.34% (342 s) | 99.33% (139 s) |
| Active FPR (seconds flagged) | 1.41% (171 s) | 1.91% (232 s) | 0.44% (1,455 s) | 0.44% (1,455 s) |
| Precision | 97.20% | 96.24% | 93.30% | 93.36% |

## 4. Speed, and what I tried

No learned option in Table 2 raised recall, so I stayed classical. Decoding is about 90% of the time, so the tool skips frames no other frame needs, keeps two a second, and runs a worker per core. On an Apple M5 Max, development clips take 603.4 s on one core (30 times realtime), or 61.5 s on 18 (297 times).

**Table 2.** Approaches tried on development clips. Most are design-time runs, so scores differ from Table 1.

| Approach | Speed | Recall | Active FPR | Result |
|---|---|--:|--:|---|
| FFmpeg black and freeze filters, tuned | Not timed | 90.1% | 1.13% | Baseline |
| Point tracking on unclear samples | 1.5 ms per check | 99.3%, not 97.7% | 1.2%, not 1.5% | Kept |
| Adding a hand detector (learned) | 10.2 ms per frame | Same | 1.19%, not 1.41% | Rejected |
| Skip all B-frames | Decoding 46x, not 29x | 95.8% | 0.6% | Rejected |
| Boosted trees (learned), held out | Not timed | 99.1% | 1.7 to 2.0% | Rejected |
| Final version | 30x on one core | 99.87% | 1.91% | Shipped |

## 5. How I checked it

An AI agent labelled the development clips before any detector ran, and I reviewed them all. New-clip labels began as the first version's output, fixed by hand, then re-checked by AI reviewers. A sweep of all 98.3 h found no missed dead stretch. 115 tests run without any real clip.

## 6. Limits and next steps

The main weakness is dim work, like phone use or work under cars, taken for a bag: on new clips, 70 of 107 rows hold no dead time, and 0.44% of active time (1,455 s) is flagged. Without the bag rule, 462 s would be flagged, but 144 s more missed. The tool flags 9.08% of steady-head work on development clips, and a motionless wearer looks put down. Neither set had frozen footage, so the freeze rule rests on synthetic tests. Next, I would judge darkness per clip and check short dark flags with a hand detector.
