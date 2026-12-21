# Finding dead time in head-worn camera footage

**Summary.** `deadtime` finds stretches of head-worn footage where the camera was put down, covered or frozen, with classical signals. It asks whether the background moves, since a worn camera sways even with a steady head, unlike a put-down one. On 106 new clips (98.3 h) it finds 99.33% of dead seconds and flags 0.44% of active ones, and on development clips it runs at 30 times realtime on one CPU core.

## 1. Problem

Dead time is a stretch of 10 s or more where the camera is put down (`still_dead`), covered or in a bag (`black`), or frozen (`frozen`). Missing it is worse than a false flag, and the tool must run at 10 times realtime on a CPU. The hard case is steady-head work, which barely moves. Recall is the share of dead seconds flagged, and the active false-positive rate (FPR) the share of active seconds flagged.

## 2. Approach

My first design read a few moving grid cells as hands at work. Bystanders and flickering light leaks move just as persistently, so it called 55 to 97% of dead time in five clips active. I asked instead whether the background moves, as it always does for a worn camera and never for a put-down one (Figure 1).

<figure>
<img src="docs/figures/background-change.svg" alt="Background change over one development clip, with the labelled stretches shaded and the thresholds at 1.0 and 10 drawn.">
<figcaption><strong>Figure 1.</strong> Background change in development clip <code>clip_018.mp4</code>. Blue is labelled dead, grey is steady-head work.</figcaption>
</figure>

**Background change.** The tool samples two grey frames a second and compares each with the frames 5 s before and after on a 6 by 8 grid, after subtracting any overall brightness shift and skipping cells blown out to white. It keeps the change of the median cell from the smaller comparison, so putting the camera down or picking it up does not spoil the 5 s beside it. The median separates a put-down camera from steady-head work. Head sway shifts every cell, while bystanders, a working hand or a burned-in clock cover fewer than half of the cells, so the median ignores them. Over 5 s, the median cell typically changes by 3 to 34 grey levels in steady-head work, and by 0.2 to 2.0 in still, black or covered footage.

**Still, moving or unclear.** Below 1.0 the camera counts as still. Sensor noise stays under this line, moving the median cell by only 0.13 to 0.93 over 0.5 s in dead footage. At 10 or more it counts as moving. For the 8.4% of samples in between, it tracks up to 200 points over the same 5 s and calls the camera still if over 80% moved under half a pixel. Head sway moves nearly every point, while a hand or a passer-by moves only a few. Flicker and moving shadows scale brightness rather than shift it, so a second comparison first matches the frames' light levels, and either can call a sample still. With 20% flicker added to real clips, it found 95% of dead time, against none without it.

**Dead footage that is not still.** Three more rules catch it (Figure 2). A camera in a bag moves and lets light leak in, but shows almost no texture (local contrast), so 10 s of texture below 0.7 at a brightness below 60 is dead, light leaks included. Grain on a covered lens is random and does not build up like motion, so the picture differs about as much over 0.5 s as over 5 s. A 5 s change below 4 and under 1.15 times the 0.5 s change is dead. A picture whose frames differ by under 0.02 grey levels for 5 s is frozen.

**From samples to intervals.** These rules find the middle of a dead stretch but can miss its edges, where the camera settles or a hand reaches in. So a sample counts as calm when it is dead or its change is under 3.0, and a calm run that holds at least 8 s of stillness becomes dead as a whole. The tool then drops pieces under 8 s, joins pieces up to 10 s apart, so a nudged camera gives one interval, and adds back 1 s at each end, which smoothing trims. Each interval is named `black` when it is dim and shows no detail, `frozen` when the freeze rule found it, and `still_dead` otherwise.

<figure>
<img src="docs/figures/pipeline.svg" alt="Pipeline: decode, background change, point tracking only where the change is unclear, dead rules, grow and join, intervals.">
<figcaption><strong>Figure 2.</strong> The pipeline. Point tracking runs only where the background change is unclear.</figcaption>
</figure>

## 3. Results

I froze a first version on 32 development clips (5.07 h). On 106 new clips (98.3 h), it cut off the edges of dead stretches and named dim but visible put-down scenes `black`, which the final version fixes.

**Table 1.** Scores per second. Precision is the share of flagged seconds that are dead.

| | Development, first | Development, final | New clips, first | New clips, final |
|---|--:|--:|--:|--:|
| Recall (dead seconds missed) | 99.85% (9 s) | 99.87% (8 s) | 98.34% (342 s) | 99.33% (139 s) |
| Active FPR (seconds flagged) | 1.41% (171 s) | 1.91% (232 s) | 0.44% (1,455 s) | 0.44% (1,455 s) |
| Precision | 97.20% | 96.24% | 93.30% | 93.36% |

I chose both fixes after seeing the new clips, so they are not a clean test of the final version. It is still the strongest, since on the new clips it misses 139 dead seconds, not 342, at equal FPR, and names 96.64% of found dead seconds right, not 85.24%. It flags 61 s more steady-head work on development clips.

## 4. Speed, and what I tried

I kept to the CPU because the task asks for it, a first filter must be cheap, and no learned option in Table 2 raised recall. Decoding takes about 90% of the time, so the tool decodes less. It skips frames no other frame needs, keeps two small grey frames a second, and runs a worker per core. On an Apple M5 Max, the development clips take 603.4 s on one core (30 times realtime), or 61.5 s on all 18 (297 times).

**Table 2.** Approaches I tried during design, on the development clips. Boosted trees were scored on left-out clips.

| Approach | Speed | Recall | Active FPR | Result |
|---|---|--:|--:|---|
| FFmpeg's black and freeze detectors, tuned | Not timed | 90.1% | 1.13% | Baseline |
| Point tracking on unclear samples | 1.5 ms per check | 99.3%, not 97.7% | 1.2%, not 1.5% | Kept |
| Adding a hand detector (learned) | 10.2 ms per frame | Same | 145 s, not 171 s | Rejected |
| Skip all B-frames | Decoding 46x, not 29x | 95.8% | 0.6% | Rejected |
| Boosted trees (learned) | Not timed | 99.1% | 1.7 to 2.0% | Rejected |

## 5. How I checked it

An AI agent labelled the development clips before any detector ran, and I reviewed them all. On the new clips, AI reviewers re-checked my labels, and a sweep of all 98.3 h found no missed dead stretch. 115 tests use synthetic video.

## 6. Limits and next steps

The main weakness is dim work, like phone use or work under a car, taken for a camera in a bag. On the new clips, 70 of 107 flagged intervals hold no dead time, and 0.44% of active time (1,455 s) is flagged. Without the bag rule this falls to 462 s, but 144 s more are missed. The tool flags 9.08% of steady-head work on development clips, and a perfectly still wearer looks like a put-down camera. Next, I would judge darkness relative to each clip and check short dark flags with a small learned hand detector.
