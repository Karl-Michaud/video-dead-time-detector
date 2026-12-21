# Finding dead time in head-worn camera footage

**Summary.** `deadtime` finds where a head-worn camera was put down, covered or frozen, using hand-built image measures, not a learned model. On 106 later clips (98.3 h), which shaped its last two fixes, it flags 99.33% of dead seconds and 0.44% of active ones. It runs at 30 times realtime on one CPU core.

## 1. Problem and data

The footage comes from head-worn cameras during work in homes and workshops. Dead time is 10 s or more in which the camera is put down (type `still_dead`), covered or in a bag (`black`), or frozen on one picture (`frozen`). The rest is active. The tool writes one row per dead interval: clip, start, end and type. The task asks for 10 times realtime on a CPU and rates a missed dead second worse than a flagged active one. Recall is the share of dead seconds flagged, and the false-positive rate (FPR) that of active seconds.

I built the tool on 32 development clips (5.07 h), labelled by an AI agent before any detector ran and checked by hand. The labels mark 1,212 active seconds as steady-head work, with the head held still. I then froze a first version. On 106 new clips (98.3 h), it cut dead stretches short and typed dim but visible put-down scenes `black`. I labelled these clips by hand from its output, AI reviewers re-checked every interval, and a pass over every clip found no unlabelled dead time. The final version fixes both faults, but I chose the fixes after seeing these clips, and labels started from the tool's output can lean toward it.

## 2. Approach

The tool decodes two grey frames per second, 320 px wide, and calls each a sample. Grey levels run from 0 to 255. Each kind of dead time has its own rule, and a sample is dead if any rule fires.

**Camera put down (`still_dead`).** A put-down camera does not move, while a worn one nearly always sways, even with a steady head. The tool compares each sample with those 5 s before and after. It subtracts the blurred frames, removes any overall brightness shift by subtracting the median pixel difference, averages the absolute difference in each cell of an 8 by 6 grid, skips cells over 30% blown out to white, and takes the median cell. The smaller comparison is the 5 s change, so a put-down or pick-up does not mark the 5 s beside it as moving. Head sway shifts every cell, while a bystander, a working hand or a burned-in clock covers under half, so the median ignores them.

<figure>
<img src="docs/figures/background-change.svg" alt="Background change over one development clip, with the labelled stretches shaded and the thresholds at 1.0 and 10 drawn.">
<figcaption><strong>Figure 1.</strong> The 5 s change (log scale) in one development clip. Shading shows the labels, the top bar the tool's flags.</figcaption>
</figure>

On the development clips, the 5 s change is typically 0.2 to 2.0 grey levels for a still or covered camera and 3 to 34 for steady-head work. A 5 s change below 1.0 counts as still, and 10 or more as moving. In between, the tool tracks up to 200 points over the same 5 s and calls the camera still if over 80% moved under half a pixel: sway moves nearly every point, a hand only a few. Flicker scales brightness rather than shifting it, so a second comparison scales one frame to match the other; either can call it still.

**Camera covered or in a bag (`black`).** The picture is dark with almost no detail, but a bag moves, and grain or light leaks on a covered lens fool the still test. The bag rule uses brightness, the median cell's mean grey level, and texture, the median cell's mean side-by-side pixel difference. A sample with brightness below 60 and texture below 0.7 is dead. Most work shows more detail, and a leak covering under half the picture leaves both medians low. The grain rule needs no darkness. Unlike motion, grain does not build up, so a sample is dead when its 5 s change is below 4 and at most 15% above its 0.5 s change.

**Frozen picture (`frozen`).** A sample is frozen when its whole-frame difference from the previous sample, as a median over 5 s, is below 0.02 grey levels, well under the sensor noise of the quietest still footage. Neither clip set had a frozen picture, so this rule is tested only on synthetic freezes.

**From samples to intervals.** The rules miss a dead stretch's edges, where the camera settles or a hand reaches in: on the new clips, no rule fired on 91% of the first version's missed dead seconds. The first fix grows stretches. A sample is calm if it is dead or its 5 s change is under 3.0, and a calm run with at least 8 s of still or frozen samples becomes dead. The tool joins pieces up to 2 s apart, drops pieces under 8 s, joins pieces up to 10 s apart, and adds 1 s at each end, where most misses lay, so every interval lasts 10 s or more. The second fix sets types: whichever rule fired, a sample is `black` only if the surrounding 30 s are dark with almost no detail, `frozen` if the freeze rule fired, and `still_dead` otherwise. A type change inside an interval starts a new row, and parts under 10 s merge into their longer neighbour.

<figure>
<img src="docs/figures/pipeline.svg" alt="Pipeline: decode, then one rule for each kind of dead time, then grow and join, then labelled intervals.">
<figcaption><strong>Figure 2.</strong> The pipeline. Each kind of dead time has its own rule, and the type is set after joining.</figcaption>
</figure>

## 3. Results

On the new clips, the final version misses 139 dead seconds, down from 342, flags no more active seconds, and types 96.64% of flagged dead seconds correctly, up from 85.24%. On the development clips it flags 61 more steady-head seconds, all in one clip.

**Table 1.** Scores per second. Dead and active: 5,951 and 12,159 s (development), 20,609 and 332,096 s (new).

| | Development, first | Development, final | New clips, first | New clips, final |
|---|--:|--:|--:|--:|
| Recall (dead seconds missed) | 99.85% (9 s) | 99.87% (8 s) | 98.34% (342 s) | 99.33% (139 s) |
| FPR (active seconds flagged) | 1.41% (171 s) | 1.91% (232 s) | 0.44% (1,455 s) | 0.44% (1,455 s) |
| Right type, of dead seconds flagged | 97.46% | 98.67% | 85.24% | 96.64% |

## 4. Speed, and other approaches

Decoding is about 90% of the work, so the tool skips frames no other frame is decoded from, keeps two per second, and runs one clip per core. On an Apple M5 Max (18 cores), the 5.07 h of development clips take 603.4 s on one core (30 times realtime) and 61.5 s on 18 (297 times), and the 98.3 h of new clips 1,361 s on 18 (260 times). No learned option beat the rules on recall.

**Table 2.** Tried on the development clips while designing. Arrows go from without to with; x is times realtime.

| Approach | Speed | Effect | Result |
|---|---|---|---|
| FFmpeg filters, tuned | Not timed | Recall 90.1%, FPR 1.13% | Baseline |
| Point tracking | 1.5 ms per check | Recall 97.7 → 99.3%, FPR 1.5 → 1.2% | Kept |
| Hand detector (learned) | 10.2 ms per frame | FPR 1.41 → 1.19%, same recall | No: small gain |
| Skipping all B-frames | Decoding 29x → 46x | Recall 99.3 → 95.8% | No: lower recall |
| Boosted trees (learned) | Not timed | Recall 99.1%, rules 99.56%, each clip held out | No: lower recall |

## 5. Limits and next steps

The main weakness is dim work, like phone use or work under cars, taken for a camera in a bag. On the new clips, 70 of 107 rows hold no dead time, but they are short: 93.36% of flagged seconds are dead (the precision). Without the bag rule, 462 active seconds would be flagged instead of 1,455, but 144 more dead ones missed. On the development clips, 110 of 1,212 steady-head seconds are flagged, since a still wearer looks put down. Next, I would judge darkness per clip and check short dark rows for hands.
