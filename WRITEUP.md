# Finding dead time in head-worn camera footage

**Summary.** `deadtime` finds where a head-worn camera was put down, covered or frozen, using hand-built measures, not a learned model. On 106 new clips (98.3 h), which I also used to choose its two final fixes, it flags 99.33% of dead seconds and 0.44% of active ones. It runs at 30 times realtime on one core.

## 1. Problem and data

The footage comes from head-worn cameras during work in homes and workshops. Dead time is 10 s or more in which the camera is put down (type `still_dead`), covered or in a bag (`black`), or frozen on one picture (`frozen`). The rest is active. The tool writes one row per dead interval: clip, start, end and type. The task asks for 10 times realtime on a CPU and rates a missed dead second worse than a flagged active one. Recall is the share of dead seconds flagged, and the false-positive rate (FPR) that of active seconds.

I built the tool on 32 development clips (5.07 h), labelled by an AI agent before any detector ran and checked by hand. The labels mark 1,212 active seconds as steady-head work (head held still). I then finished a first version, which on 106 new clips (98.3 h) cut dead stretches short and typed dim but visible put-down scenes `black`. I labelled them by hand from its output, AI reviewers re-checked every interval, and a sweep of every clip at one frame per 3 s found no unlabelled dead time. The final version fixes both; I chose the fixes after seeing these clips, and labels started from the tool's output may favour it.

## 2. Approach

The tool decodes two grey frames per second, 320 px wide, and calls each a sample. Grey levels run from 0 to 255. Each kind of dead time has its own rule, and a sample is dead if any rule fires.

**Camera put down (`still_dead`).** A put-down camera does not move; a worn one nearly always sways, even with a steady head. The tool compares each sample with those 5 s before and after. It subtracts the blurred frames, removes any overall brightness shift by subtracting the median pixel difference, averages the absolute difference in each cell of an 8 by 6 grid, skips cells over 30% blown out to white, and takes the median cell. The 5 s change is the smaller of the before and after values, so a put-down or pick-up does not mark the 5 s beside it as moving. Head sway shifts every cell, while a bystander, a working hand or a burned-in clock covers under half, so the median ignores them.

<figure>
<img src="docs/figures/background-change.svg" alt="Background change over one development clip, with the labelled stretches shaded and the thresholds at 1.0 and 10 drawn.">
<figcaption><strong>Figure 1.</strong> The 5 s change (log scale) in one development clip. Shading shows the labels, the top bar the tool's flags.</figcaption>
</figure>

On the development clips, the 5 s change is typically 0.2 to 2.0 grey levels for a still or covered camera and 3 to 34 for steady-head work. Below 1.0 counts as still, and 10 or more as moving. Between them fall the noisiest still footage and the calmest steady-head work; there the tool tracks up to 200 points over the 5 s before and after and calls the camera still if over 80% moved under half a pixel either way: sway moves nearly every point, a hand only a few. Flicker scales brightness rather than shifting it, so a second comparison scales one frame to match the other; either may call it still.

**Camera covered or in a bag (`black`).** The picture is dark with almost no detail, but a bag moves, and grain or light leaks on a covered lens fool the still test. The bag rule uses brightness, the median cell's mean grey level, and texture, the median cell's mean side-by-side pixel difference. A sample with brightness below 60 and 10 s median texture below 0.7 is dead. Most work shows more detail, and a leak covering under half the picture leaves both medians low. The grain rule ignores darkness: unlike head sway, sensor grain does not build up over time, so a sample is dead when its 5 s change is below 4 and at most 15% above its 0.5 s change, the same measure against the previous sample.

**Frozen picture (`frozen`).** A sample is frozen when its whole-frame difference from the previous sample, as a median over 5 s, is below 0.02 grey levels, well under the sensor noise of the quietest still footage. Neither clip set had a frozen picture, so this rule is tested only on synthetic freezes.

**From samples to intervals.** The first version flagged only the still middle of a dead stretch, missing its edges, where the camera settles, the light flickers or a hand reaches in: on the new clips, no rule fired on 91% of its missed seconds. The first fix grows stretches. A sample is calm if it is dead or its 5 s change is under 3.0, and a calm run turns dead if the put-down or freeze rule fired on at least 8 s of it; bag and grain flags do not count. It joins pieces up to 2 s apart, drops pieces under 8 s, joins those up to 10 s apart, and adds 1 s at each end, so intervals last 10 s or more. The second fix sets types: `black` if the surrounding 30 s have low median brightness and texture, whatever rule fired, then `frozen` if the freeze rule fired, else `still_dead`. A type change starts a new row; parts under 10 s join their longer neighbour.

<figure>
<img src="docs/figures/pipeline.svg" alt="Pipeline: decode, then one rule for each kind of dead time, then grow and join, then labelled intervals.">
<figcaption><strong>Figure 2.</strong> The pipeline. Each kind of dead time has its own rule, and the type is set after joining.</figcaption>
</figure>

## 3. Results

On the new clips, the final version misses 139 dead seconds, down from 342, and types 96.64% of flagged dead seconds correctly, up from 85.24%. It flags the same 1,455 active seconds: growth added no active seconds there, and the typing fix only renames.

**Table 1.** Scores per second. Seconds with a blocked view or an unclear label are not scored.

| | Development, first | Development, final | New clips, first | New clips, final |
|---|--:|--:|--:|--:|
| Recall, % (dead s missed) | 99.85% (9 s) | 99.87% (8 s) | 98.34% (342 s) | 99.33% (139 s) |
| FPR, % (active s flagged) | 1.41% (171 s) | 1.91% (232 s) | 0.44% (1,455 s) | 0.44% (1,455 s) |
| Right type, % of dead flagged | 97.46% | 98.67% | 85.24% | 96.64% |

## 4. Speed, and other approaches

Decoding is about 90% of the work, so the tool skips frames no other frame needs, keeps two a second, and runs a clip per core. On an Apple M5 Max, the 5.07 h of development clips take 603.4 s on one core (30 times realtime) and 61.5 s on all 18 (297 times). Neither learned option raised recall.

**Table 2.** Tried on the development clips at earlier design stages, so baselines differ. Arrows go from without to with.

| Approach | Speed | Effect | Result |
|---|---|---|---|
| Point tracking | 1.5 ms per check | Recall 97.7 → 99.3%, FPR 1.5 → 1.2% | Kept |
| Hand detector (learned) | 10.2 ms per frame | FPR 1.41 → 1.19%, same recall | No: small gain |
| Skipping all B-frames | Decoding 1.6x faster | Recall 99.3 → 95.8% | No: lower recall |
| Boosted trees (learned) | Not timed | Recall 99.1%, rules 99.56%, each clip held out | No: lower recall |

## 5. Limits and next steps

The main weakness is dim work, like phone use or under-car work, taken for a bagged camera. On the new clips, 70 of 107 rows hold no dead time, yet 93.36% of flagged seconds are dead (the precision). Dropping the bag rule would flag 462 active seconds instead of 1,455 but miss 144 more dead ones; missed dead time costs more, so I kept it. The final version flags 110 of the 1,212 steady-head seconds, 61 more than the first. Next, I would judge darkness per clip and check short dark rows for hands.
