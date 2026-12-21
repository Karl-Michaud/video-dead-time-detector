# Finding dead time in head-worn camera footage

**Summary.** Head-worn camera footage holds long stretches in which the camera was put down, covered or frozen. I built `deadtime` to find them with classical image signals on a CPU. It asks whether the background moves, because a worn camera sways even with a steady head, and a put-down camera does not. On 106 later clips (98.3 h), it finds 99.33% of dead seconds, flags 0.44% of active seconds, and runs at 30 times realtime on one CPU core.

## 1. Problem

Dead time is a stretch of 10 s or more in which the camera is put down (`still_dead`), covered or in a bag (`black`), or frozen (`frozen`). The task ranks missed dead time above false flags and asks for 10 times realtime on a CPU. The hard case is a wearer who holds their head steady to work. I score each second. Recall is the share of dead seconds flagged, the active false-positive rate (FPR) is the share of active seconds flagged, and precision is the share of flagged seconds that are dead.

## 2. Approach

My first design looked for moving hands. Bystanders and light leaks move too, so it called 55 to 97% of the dead time in five clips active. I asked instead whether the background moves. A worn camera's background never holds still, and a put-down camera's always does, whatever moves in front of it (Figure 1).

<figure>
<img src="docs/figures/background-change.svg" alt="Background change over one development clip, with the labelled stretches shaded and the thresholds at 1.0 and 10 drawn.">
<figcaption><strong>Figure 1.</strong> Background change in development clip <code>clip_018.mp4</code>. Blue spans are labelled dead, and grey is steady-head work. Inside the put-down stretch, 29 s fall in the unclear band, and point tracking calls all of them still.</figcaption>
</figure>

To measure the background change, the tool compares each frame with the frames 5 s before and after on a 6 by 8 grid, removes the overall brightness shift, and keeps the change of the median cell. A hand, a passer-by or a burned-in clock covers fewer than half of the cells, so the median ignores it. Sensor noise moves the change by only 0.13 to 0.93. Below 1.0 the camera counts as still, and at 10 or more as moving. In between, the tool tracks points over 5 s and calls the camera still if over 80% of them moved under half a pixel. A second comparison first matches the light level, so flicker does not count as motion.

<figure>
<img src="docs/figures/pipeline.svg" alt="Pipeline: decode, background change, point tracking only where the change is unclear, dead rules, grow and join, intervals.">
<figcaption><strong>Figure 2.</strong> The pipeline. Point tracking runs only where the background change is unclear.</figcaption>
</figure>

Three more rules in Figure 2 catch dead footage that is not still. Ten seconds of dark footage with almost no texture is a camera in a bag, even with light leaks. Grain on a covered lens changes the picture almost as much over 0.5 s as over 5 s, so it counts as noise. A frozen picture barely changes for 5 s. Each dead stretch then grows over its calm edges, and stretches up to 10 s apart are joined.

## 3. Results

I built a first version on 32 development clips (5.07 h). Then 106 new clips (98.3 h) showed two faults (Table 1). The first version cut off the edges of dead stretches, where the camera settles or a hand reaches in, and named dim but visible put-down scenes `black`. The final version grows each dead stretch over its calm edges, and names a stretch `black` only when it also shows no detail.

**Table 1.** Scores per second. The new clips are unseen by the first version only.

| | Development, first | Development, final | New clips, first | New clips, final |
|---|--:|--:|--:|--:|
| Recall (dead seconds missed) | 99.85% (9 s) | 99.87% (8 s) | 98.34% (342 s) | 99.33% (139 s) |
| Active FPR (seconds flagged) | 1.41% (171 s) | 1.91% (232 s) | 0.44% (1,455 s) | 0.44% (1,455 s) |
| Precision | 97.20% | 96.24% | 93.30% | 93.36% |

I chose both rules after seeing the new clips, so those clips are not a clean test of the final version. I believe it is still the strongest because it misses the fewest dead seconds, the costliest error. On the new clips it misses 139 s instead of 342 s at the same FPR, and names 96.64% of found dead seconds correctly instead of 85.24%. It costs 61 more flagged seconds of steady-head work in one development clip.

## 4. Speed, and what I tried

I kept to the CPU because the task asks for it, a first filter must be cheap, and classical signals already reach 99.87% recall. No learned option in Table 2 raised recall. Decoding takes about 90% of the time, so the tool decodes less. It skips frames no other frame needs, keeps two small grey frames a second, tracks points only around the 8.4% of unclear samples, and runs one worker per core. On an Apple M5 Max, the development clips take 603.4 s on one core (30 times realtime), or 61.5 s on 18 cores (297 times).

**Table 2.** Approaches I tried during design, on the development clips. Boosted trees were scored on left-out clips.

| Approach | Speed | Recall | Active FPR | Result |
|---|---|--:|--:|---|
| FFmpeg's black and freeze detectors, tuned | Not timed | 90.1% | 1.13% | Baseline |
| Background change only | Same decoding | 97.7% | 1.5% | Base |
| Plus point tracking | 1.5 ms per check | 99.3% | 1.2% | Kept |
| Plus a hand detector (learned) | 10.2 ms per frame | Same | 145 s, not 171 s | Rejected |
| Skip all B-frames | Decoding 46x, not 29x | 95.8% | 0.6% | Rejected |
| Boosted trees (learned) | Not timed | 99.1% | 1.7 to 2.0% | Rejected |

## 5. How I checked it

An AI agent labelled the development clips before any detector ran, and I reviewed every clip. A blind second labeller agreed on 99.8% of seconds where both were sure. Two rounds of independent agents found about 28 wrong figures and a bug that flagged video at one frame per second as frozen, all fixed. The first build matched the prototype array by array, and 115 tests run on synthetic video. I labelled the new clips by correcting the first version's output, so AI reviewers re-checked each interval, and a sweep of all 98.3 h found no missed dead stretch. The [README](README.md) gives full results and how to reproduce them.

## 6. Limits and next steps

The main weakness is dim work, such as phone use or work under a car, taken for a camera in a bag. On the new clips, 70 of the 107 flagged intervals hold no dead time, and the tool flags 1,455 active seconds, 0.44% of active time. Without the bag rule, 462 s would be flagged wrongly but 144 s more missed, so I kept it. The tool also flags 9.08% of steady-head work on the development clips, and a perfectly still wearer looks like a put-down camera. Next, I would judge darkness against each clip's own baseline, and check short dark candidates with a small learned hand detector.
