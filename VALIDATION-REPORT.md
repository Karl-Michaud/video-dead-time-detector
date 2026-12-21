# Validation report

Measured on 2026-12-16 and 17, before any detector code was written. The goal was to test the design in the master doc (the original private design document) on the real clips and keep only what survived.

**Later changes:** this report covers the first version. Decisions 38 to 40 in `DECISIONS.md` record the two rules added afterwards and the scores on 106 unseen clips. Current scores are in `README.md`.

**Read this first.** A red-team review on 2026-12-17 led to version 2 of the design, and a second round tested that. The next two sections cover them. Every section after that describes version 1 and is kept as the evidence behind its choices.

## Red-team review and version 2

Five agents worked separately and could report only what a run had shown. One checked the claims, one rebuilt the detector from the plan's text, one labelled all 32 clips blind, one tried to break the detector and one attacked the method.

**Scores, all 32 clips, strict boundaries unless marked**

| Labels | Version | Recall | Precision | F1 | Active FPR |
|---|---|---|---|---|---|
| Reviewed by Karl | 1 | 99.55% | 97.2% | 98.4% | 1.41% |
| **Reviewed by Karl** | **2** | **99.85%** | **97.2%** | **98.5%** | **1.41%** |
| Reviewed, ±3 s | 2 | 99.95% | 97.5% | 98.7% | 1.22% |
| Blind, only what that agent was sure of | 1 | 98.1% | 98.9% | 98.5% | 0.56% |
| **Blind, only what that agent was sure of** | **2** | **98.7%** | **98.9%** | **98.8%** | **0.55%** |
| Blind, every stretch it leaned towards calling dead | 2 | 97.2% | 97.4% | 97.3% | 1.31% |
| Reviewed, obstructed counted as dead | 2 | 98.0% | 97.2% | 97.6% | 1.41% |

- **The labels hold up.** Where both were sure, the blind labels agree with Karl's on 99.8% of 17,018 seconds (kappa 0.996).
- **Where they differ:** the blind labels call clip 004 from 4:05 to 5:04 dead (sure), and lean towards dead for clip 018 from 0:12 to 0:58 and clip 031 from 6:42 to the end. They do not flag the two face stretches in clip 023.
- **The result was rebuilt independently.** A detector written from the plan's text alone scored 99.54% recall at 1.42% FPR for version 1.
- **By category, version 2:** steady-head 4.0%, dim 13.5% and overexposed 0% wrongly flagged. Recall is 99.8% on still and 99.9% on black footage.
- **On unseen clips, version 1:** leaving out one clip at a time gives 7.5% on steady-head and 15.4% on dim footage, worse than the fitted scores. Tuned on random halves, FPR passed 2% in 47% of 1,000 splits in this round. Round 2 found 42% for both versions.
- **One camera is hardly tested.** Camera B has 5 s of dim active footage and no overexposed footage in these clips.

**What the attacks broke.** Built from real clips at the 320 px working size. Recall on dead footage, version 1 against version 2:

| Attack | Version 1 | Version 2 |
|---|---|---|
| Brightness flicker of 5%, 10%, 20% | 56%, 18%, 0% | 97%, 97%, 97% |
| Moving shadow, 10% and 20% deep | 49%, 5% | 97%, 96% |
| Noise on a dark or covered lens, sigma 3, 4, 6 | 79%, 30%, 0% | 100%, 100%, 100% |
| Moving bag for 12, 15, 20 s | 49%, 49%, 82% | 82%, 93%, 97% |
| Moving bag at 2x brightness | 65% | 67% |
| Frozen picture of a bright scene | 75% | 100% |
| Surface shaking by 2 px in 1280 | 29% | 52% |
| Camera nudged every 8 s, every 6 s | 87%, 0% | 87%, 0% |

Wrongly flagged active footage:

| Attack | Version 1 | Version 2 |
|---|---|---|
| Bright clips at camera B's levels, worst clip | 191 s | 0 s |
| Five dim stretches as recorded, then at 0.85, 0.7, 0.5 brightness | 25%, 25%, 51%, 79% | 25%, 30%, 49%, 73% |
| Active stretches of 12 and 15 s between two bag spans | 72%, 71% | 33%, 30% |
| Active stretches of 6 and 9 s between two bag spans | 78%, 74% | 100%, 100% |
| Active footage with noise of sigma 4 and 6 | 2%, 2% | 8%, 9% |

- **The last two rows are costs of version 2.** Joining spans up to 10 s apart loses short work between them. The noise rule brings false positives on noisy footage back to the level of clean footage (9% on these 18 stretches, which are mostly hard cases).
- **The fixes were chosen on the same 32 clips**, so the gain on new footage may be smaller.
- **FFmpeg was tested unfairly at first.** Tuned over 6 freeze and 12 black settings, it reaches 90.1% recall at 1.13% FPR, not 77.7%.
- **Simpler methods did not match.** Tuned without the clip being scored, boosted trees on the same signals, without tracking, reach 99.1% at 1.7 to 2.0%, against 99.56% at 1.84% for version 1.

**Speed of version 2.** Same machine, full pipeline from opening the files to final spans:

| Clips at once | Wall-clock | Runs | Speed |
|---|---|---|---|
| 1 | 686 s | 1 | **27x** realtime |
| 6 | 129 to 132 s | 3 | 139x |
| 12 | 80 s | 3 | 228x |
| 18 | 66 to 113 s | 3 | 277x, median |

The 113 s run was the first one, when other work may still have been running. In the two later pairs, version 1 took 63 and 64 s.

**Speed varies between sessions.** A second full timing on 2026-12-18, with the low frame rate fix, gave 23x with one clip at a time, 69 to 91x with 6, 142 to 178x with 12 and 181 to 280x with 18. Every run is above the brief's 10x. Analysis is about 10% of the processing time, roughly twice version 1's.

**The shipped tool** takes 65.3 s with 18 workers (280x) and 625.8 s with one (29x). See decision 37.

## Round 2: attacking version 2

Three new agents rebuilt version 2 from the plan's text, rechecked every number, and tried to break it. This was the last round (decision 30).

**What held**

- **Rebuilt from the text alone:** 99.82 to 99.85% recall and 1.40 to 1.41% FPR, with no invalid rows and the same output for any number of workers.
- **Claims:** about 310 were reproduced, 13 were wrong and 12 overstated. All are corrected here and in the plan. Claims with no saved result behind them were measured again or removed.

**One serious bug, fixed.** Version 2 treated a missing frame as a frozen picture, so it flagged active footage at low frame rates. Share of active footage flagged, in real encoded files:

| Frame rate | Before the fix | After |
|---|---|---|
| 1 fps | 99 to 100% | 0% |
| 2 fps | 12 to 96% | 0% |
| 3 fps | 0 to 51% | 0% |
| 4 fps | 0 to 29% | 0% |
| 5 and 10 fps | 0% | 0% |

The range is across three encoder settings. After the fix, dead footage at these rates is still fully found, frozen bright scenes are still found (98 to 100%), and the spans on the 32 clips do not change.

**Does each version 2 change earn its place?** Each was removed in turn. On the 32 clips only the longer join matters. The others are there for these cases, in real encoded files:

| Change | With it | Without it |
|---|---|---|
| Light matching, 5% and 20% flicker, recall | 93%, 95% | 47%, 0% |
| Noise rule, grainy covered lens, recall | 100% | 25% |
| Freeze rule, frozen bright scenes, recall | 100% | 75% |
| 10 s bag window, moving bags of 10 to 15 s, found | 50 of 63 | 36 of 63 |
| Cutoff 215, bright clips at camera B's levels, wrongly flagged | 0% | 33% |

**What the changes cost**

- **Noise rule:** over all clips with heavy simulated grain, FPR is 1.05% with it and 0.45% without. On the worst grainy stretches it is 43% against 16%.
- **Dim footage:** at 0.7 brightness FPR is 2.5% against 2.0% for version 1, and at 0.5 it is 14.4% against 12.9%. Clips 005, 007 and 015 are left out, because darkening their blown-out scenes is not realistic.
- **Low contrast:** at 30% contrast FPR is 3.6% against 3.1%, and at 12% it is 11.8% against 8.5%.
- **Longer join:** work of 10 s or less between two dead spans is lost.
- **Noise in the table above is harsher than real files.** Encoding smooths grain, so version 1 found 95% at sigma 3 in encoded files, not 79%.

**On clips left out of the tuning.** Each clip is scored with constants tuned on the other 31, aiming for 1.5% FPR:

| Retuned | Version | Recall | FPR | Steady-head | Dim |
|---|---|---|---|---|---|
| Five fitted thresholds | 1 | 99.41% | 1.92% | 8.3% | 15.4% |
| | **2** | **99.61%** | **1.83%** | **6.8%** | **15.8%** |
| Every constant, median of 8 searches | 1 | 99.55% | 1.85% | 8.2% | 11.9% |
| | 2 | 99.27% | 2.06% | 5.9% | 21.5% |

Version 2 is better in one test and worse in the other, so its gain on new footage is not proven.

- **Random halves:** tuned on 16 clips and scored on the other 16, FPR passes 2% in 42% of splits, for both versions.
- **Across cameras:** tuned on camera B and scored on camera A, version 2's FPR is 2.6 to 3.2%.
- **Half brightness, all 32 clips:** 13.9% FPR for version 2, against 12.4% for version 1.

**Final version, all measurements repeated after the fix:** 99.85% recall, 97.2% precision, 98.5% F1 and 1.41% FPR on the reviewed labels (9 s missed, 171 s wrongly flagged). With ±3 s: 99.95% and 1.22%. Blind labels: 98.66% and 0.55%. Spliced spans of 10 to 15 s: 167 of 168 found. Spans of 10 to 12 s cut off by a clip edge: 88 of 96 found, none written as a row under 10 s. Samples of four clips in six formats (H.264, H.265, VP9, 15 fps, 60 fps, 640x400) give the same spans within 1.5 s.

## Version 1: result

The planned design does not work on these clips, and a simpler one does.

| Design | Recall | Precision | F1 | Active FPR |
|---|---|---|---|---|
| Master doc Tier 1, thresholds as written | 61.7% | 99.6% | 76.2% | 0.1% |
| Master doc Tier 1, retuned on dev clips | 65.4% | 98.5% | 78.6% | 0.5% |
| **Chosen design, all 32 clips** | **99.6%** | **97.2%** | **98.4%** | **1.4%** |
| Chosen design tuned on 17 dev clips only, scored on the other 15 | 99.4% | 97.2% | 98.3% | 1.9% |

The chosen design extends each span by 1 s at both ends (see "Missed seconds"). That step was added last, so **every later table shows the design without it**, at 99.3% recall and 1.2% FPR, unless it says otherwise.

Scores are per second with strict boundaries. All 23 labelled dead spans were found, and the worst-covered one is 91% covered.

**How far to trust these numbers**

- An AI agent (Claude) made the labels by eye. Karl then checked all 32 clips, starting from those labels, so the check is not blind. The scores barely move (see "Version 1: scores on the reviewed labels").
- The final thresholds are fitted on all 32 clips, so that row is not a held-out score. The last row is the better guide to new footage.
- Even that row is not blind. I had viewed every clip, and some design choices used all of them: which signals to use, the 5 s gap, the grid, and the features of the bag rule.
- **FPR on new footage is uncertain.** Retuning 32 times, each time leaving out the clip being scored, gives these results:

| Tuning aims for | Recall | FPR | 95% range for FPR |
|---|---|---|---|
| FPR up to 2%, with the 1 s extension | 99.6% | 2.4% | 0.6 to 4.8% |
| **FPR up to 1.5%, with the 1 s extension (used)** | 99.6% | 1.9% | 0.5 to 3.7% |
| FPR up to 1.2%, without the extension | 99.3% | 1.7% | 0.4 to 3.4% |

- That is why tuning aims for 1.5%: aiming for exactly 2% lands over the limit. Even with this margin, staying under 2% on new footage is not assured.

## Version 1: scores on the reviewed labels

Karl finished checking all 32 clips on 2026-12-17. These scores use the chosen design with the 1 s extension, and the detector was not retuned.

| Labels | Recall | Precision | F1 | Active FPR |
|---|---|---|---|---|
| Original, strict | 99.6% | 97.2% | 98.4% | 1.4% |
| **Reviewed, strict** | **99.6%** | **97.2%** | **98.4%** | **1.4%** |
| Reviewed, ±3 s | 99.8% | 97.5% | 98.7% | 1.2% |
| Reviewed, 15 held-out clips, tuned on the other 17 | 99.4% | 97.2% | 98.3% | 1.9% |
| Reviewed, with obstructed footage counted as dead | 97.7% | 97.2% | 97.5% | 1.4% |

- **Not scored:** 23 s marked "leave out", in five short gaps where the camera is being moved. Obstructed footage, 114.5 s in clips 004 and 023, is scored only in the last row.
- **Left-out gaps do not hide much.** Counting all 23 s as dead gives 99.3% recall.
- **Where it breaks the brief's keep list:** 147 of the 171 wrongly flagged seconds are in clips 006, 007, 012 and 030, which Karl confirmed have no dead time. That is 4.0% of our steady-head test footage and 13.7% of our dim test footage. None of the bright test footage is flagged.

## Setup

- **Clips:** 32 clips, 18,255 s (5.07 h). Camera A is 1280x800. Camera B has a burned-in clock and comes in 1920x1080, 1280x720 and 848x480.
- **Labels:** 5,923 s dead across 17 clips, 169 s ambiguous and not scored, about 12,154 s active. Labels were written before any detector ran.
- **Split:** by clip, 17 dev and 15 held-out, fixed random seed.
- **Machine:** Apple M5 Max, 18 cores, 64 GB, macOS 26.7.3. Python 3.12, PyAV 19.1.0, OpenCV 5.1.0.
- **Scores:** recall is the share of dead seconds flagged. Active FPR is the share of active seconds flagged. "±3 s" ignores errors within 3 s of a labelled boundary.

## Version 1 in short

1. Sample 2 frames per second as 320 px wide greyscale.
2. Compare each sample with those 5 s before and after. Take the median grid cell, ignoring blown-out cells and overall brightness shifts.
3. Low change means the camera is still. In-between change goes to point tracking (Tier 2).
4. A separate rule flags dark footage with almost no texture for 30 s, which catches moving bags.
5. Join gaps of up to 2 s and keep spans of 8 s or more.

It works because a worn camera always sways, so the whole background shifts. A bystander or a hand moves only part of the picture.

## Why the original design failed

It assumed that persistent motion in a few cells means hands at work, and let that veto "dead". In the dead time of five clips it would have fired this often:

| Clip | 18 | 22 | 23 | 26 | 31 |
|---|---|---|---|---|---|
| Share of dead time vetoed | 69% | 86% | 67% | 55% | 97% |

The causes were seated bystanders and flickering light leaks, which are just as persistent as hands. Removing the veto did not save it: recall fell to 44.9%.

## Noise floor

| Measure, in grey levels | Range |
|---|---|
| Median cell change over 0.5 s, dead spans where nothing moves | 0.13 to 0.93 |
| Per-clip floor | 0.10 to 1.18 |
| Typical change over 5 s, still, black and covered spans | 0.2 to 2.0 |
| Typical change over 5 s, the moving bag in clip 026 | 9.8 |
| Typical change over 5 s, steady-head work | 3 to 34 |

- Dividing by the per-clip floor made results worse: recall at 1% FPR fell from 97.6% to 55.8%. Clips with no still moment have no true floor to measure.
- The moving bag overlaps with steady-head work, which is why it needs its own rule.

## Results by category

Chosen design, all clips, original labels, strict boundaries.

| Dead time found | Share | Seconds | | Active footage wrongly flagged | Share | Seconds |
|---|---|---|---|---|---|---|
| Still camera | 98.6% | 2,092 | | Steady-head work | 3.4% | 1,212 |
| Black or bag | 99.9% | 3,618 | | Dim but usable | **12.9%** | 650 |
| Covered lens | 96.2% | 213 | | Overexposed | 0% | 1,153 |
| | | | | Idle wearer | 0% | 96 |

- **Weakest point:** dim work. Nearly all 141 wrongly flagged seconds come from clips 006, 007, 012 and 030. All four are dark.
- **Labels:** 97.5% of found dead seconds get the right class between black and still. Covered lenses count as black here. The misses are covered lenses near a light.
- **Ambiguous footage, not scored:** about 25 of 169 s are flagged. 15.5 s of that is clip 004 going into a bag, and 9 s is the start of clip 018. Almost all of the handled-camera opening of clip 023 is kept.
- **Boundaries:** the median error is 0.5 s over 25 boundaries, and 96% fall within 3 s.
- **With ±3 s tolerance:** 99.7% recall, 97.8% precision, 98.7% F1 and 1.1% FPR on all clips. Held-out clips give 99.6%, 97.8%, 98.7% and 1.5%.

## Missed seconds

The brief ranks missed dead time as the worse error, so I listed every missed second. Without the extension there are 41, and most sit at the start or end of a dead span. No span is missed outright.

| Change | Missed seconds removed | False positive seconds added |
|---|---|---|
| **Extend each span by 1 s at both ends** | 17 | 32 |
| Extend by 0.5 s | 9 | 19 |
| Raise the bag texture threshold to 0.8 | 6 | 19 |
| Raise it to 0.9 | 9 | 80 |
| Lower the share of points to 0.5 | 4 | 56 |

The 1 s extension is the best trade. With it, all 32 clips score as follows:

- **By class:** still 99.0%, black or bag 99.97%, covered lens 98.6%.
- **Wrongly flagged:** steady-head 4.0%, dim 13.7%, overexposed 0%, idle wearer 0%.
- **With ±3 s tolerance:** 99.9% recall at 1.2% FPR. Tuned on dev only, the held-out clips give 99.8% at 1.7%.

Tuning without the two moving-bag clips picks the same thresholds and still finds 99.7% of their dead time, so the bag rule is not fitted to those two clips.

## Ablations

**Parts of the design**, at the chosen thresholds. Without Tier 2, the still threshold is 2.0 on its own.

| Variant | Recall, all | FPR, all | Recall, held-out | FPR, held-out |
|---|---|---|---|---|
| Full design | 99.3% | 1.2% | 99.1% | 1.6% |
| Without Tier 2, still threshold raised to 2.0 | 97.7% | 1.5% | 98.9% | 1.6% |
| Without the bag rule | 93.2% | 0.7% | 98.7% | 0.8% |
| Without both | 91.3% | 1.3% | 98.6% | 1.2% |

Most of the benefit of Tier 2 and the bag rule appears in the dev clips, because both moving-bag clips landed there. On held-out clips the bag rule costs more false positives than the recall it adds. It stays because the brief names bags with light leaks as dead time.

**Global difference against grid.** Same pipeline without Tier 2, each row retuned on dev to at most 2% FPR.

| Background change measured as | Recall, all | FPR, all | Recall, held-out | FPR, held-out |
|---|---|---|---|---|
| **Median of a 6x8 grid** | 98.0% | 1.8% | 98.9% | 1.6% |
| Median of a 4x3 grid | 97.9% | 1.7% | 99.0% | 1.7% |
| Whole-frame average | 96.9% | 1.6% | 98.6% | 1.7% |

The grid adds about 1 point. Most of the gain comes from comparing over 5 s in both directions. A whole-frame average over 0.5 s, scaled by the noise floor and without a bag rule, reaches only 64.2% recall at 0.7% FPR.

**Sampling rate, resolution and comparison gap.** Tier 1 and the bag rule only, retuned on dev for each row, all clips. These accuracy rows come from an earlier version that read frames through FFmpeg, so compare them with each other and not with the tables above.

| Setting | Recall | FPR |
|---|---|---|
| **2 fps, 320 px, 5 s gap** | 97.9% | 1.8% |
| 1 fps | 97.8% | 1.8% |
| 5 fps | 98.1% | 1.9% |
| 160 px wide | 97.0% | 1.5% |
| 640 px wide | 98.6% | 1.8% |
| 2 s gap | 97.4% | 1.9% |
| 1 s gap | 97.4% | 1.7% |
| 0.5 s gap | 96.8% | 1.7% |
| Looking back only, not ahead | 96.3% | 1.6% |
| Keeping blown-out cells | 99.2% | **7.6%** |

Sampling rate barely changes accuracy. 640 px gains 0.7 points. Tier 2 gains 1.6 points at almost no cost.

## Tier 2 and Tier 3

- **Tier 2 trigger rate:** 8.4% of samples are ambiguous. Tracking runs at 13.9% of sample times, because the smoothing needs 6 extra samples on each side. A check takes 1.5 ms in the typical clip and 2.3 ms in the slowest.
- **Tier 2 value:** on the ambiguous samples, recall at 1% FPR rises from 23% to 64%. That comparison used all 32 clips. The useful signal is the share of points that moved under half a pixel. The homography measures in the master doc gave no usable threshold.
- **Tier 3 (MediaPipe Hands):** 10.2 ms per frame. It finds a hand in 28% of active seconds, 0.2% of still seconds and no black or covered seconds. As a final check on an earlier version it cut version 1's false positives from 171 s to 145 s with no loss of recall.
- **Tier 3 trigger rate:** not measured. Tier 2 settles every ambiguous sample, so the master doc's "still ambiguous" group no longer exists.

## Sensitivity

Each threshold moved alone, all clips. Cells show recall / FPR. The chosen values give 99.3% / 1.2%.

| Threshold | Chosen | x0.5 | x0.75 | x1.25 | x1.5 |
|---|---|---|---|---|---|
| Still below (grey levels) | 1.0 | 99.3 / 1.2 | 99.3 / 1.2 | 99.3 / 1.2 | 99.3 / 1.2 |
| Moving above (grey levels) | 10 | 99.1 / 1.2 | 99.2 / 1.2 | 99.4 / 1.2 | 99.4 / 1.2 |
| Share of points that stayed put | 0.8 | 99.4 / 1.9 | 99.4 / 1.5 | 95.8 / 0.8 | not possible |
| **Bag rule, texture below** | 0.7 | 95.3 / 0.7 | 98.4 / 0.8 | 99.4 / 1.7 | 99.5 / **2.8** |
| Bag rule, brightness below | 60 | 99.2 / 1.1 | 99.2 / 1.2 | 99.4 / 1.2 | 99.4 / 1.2 |
| Minimum length (s) | 8 | 99.3 / 1.2 | 99.3 / 1.2 | 99.3 / 1.0 | 99.3 / 0.9 |

- The texture threshold is the real trade-off between recall and false positives.
- The share of points is close to a slope. Recall is 99.2% at 0.85, 98.6% at 0.90 and 97.2% at 0.95. At 1.0, tracking never marks a sample still.
- The minimum length looks harmless here only because the shortest dead span in the original labels is 15.5 s, and 12.5 s in the reviewed ones. The next section tests shorter ones.

## Dead spans close to 10 s

I spliced real put-down and covered footage into real active footage, 42 times per length. A span counts as found when at least half of it is flagged.

| Span length | Found, 9 s minimum | Found, 8 s minimum |
|---|---|---|
| 10 s | 41 of 42 | 41 of 42 |
| 11 s | 40 of 42 | 41 of 42 |
| 12 s | 42 of 42 | 42 of 42 |
| 15 s | 41 of 42 | 42 of 42 |

The plan uses 8 s. It finds two more spans and adds no false positives on the 32 clips. The cost is that a dead span of 8 to 10 s may also be flagged.

**New cameras.** Tuning on camera A and testing on B gives 98.5 to 99.4% recall at 0.1 to 0.2% FPR, depending on the FPR aimed for. Tuning on B and testing on A gives 99.3% at **3.9%**, over the limit.

## Throughput

Full 5-hour pack, from opening the files to final segments, using the validation prototype. One process per clip, one decode thread each, nothing else heavy running.

| Clips at once | Wall-clock, median | Range | Runs | Speed |
|---|---|---|---|---|
| 1 | 601 s | 601 to 602 s | 3 | **30x** realtime |
| 6 | 123 s | 122 to 125 s | 5 | 149x |
| 12 | 73 s | 72 to 80 s | 5 | 251x |
| 18 | 61 s | 60 to 61 s | 5 | **301x** |

- One core is already three times faster than the 10x target. A core could be three times slower than this one and still meet it.
- Decoding and resizing take 94% of the time with one worker. All the analysis, Tier 2 included, takes 34 s for 5 hours.
- Every run produced the same number of segments.
- These figures are for this Mac only.

### Decode settings

Decoding is nearly all of the cost. One thread, decode and resize only, through the FFmpeg command line, 180 s of video per file, median of 3 runs, measured again on 2026-12-18.

| What the decoder skips | 1280x800 | 1920x1080 | 848x480 |
|---|---|---|---|
| Nothing | 20x | 14x | 44x |
| **Frames no other frame needs** | 29x | 22x | 72x |
| All B-frames | 46x | 38x | 119x |
| Everything but keyframes | 891x | 1,071x | 1,996x |

Effect on accuracy at the chosen thresholds, all clips:

| Decoder skips | Recall | FPR |
|---|---|---|
| Nothing | 99.1% | 1.2% |
| **Frames no other frame needs** | 99.3% | 1.2% |
| All B-frames | 95.8% | 0.6% |

- **Chosen:** skip the frames no other frame needs. It is faster with no measurable loss. Skipping all B-frames loses dead time even after retuning (97.8 to 98.3% recall).
- **Keyframes as a first pass:** keyframes are 8.3 s apart, so a 10 s stretch can contain only one. In spliced tests this found 2 of 10 stretches lasting 10 s, against 9 of 10 for the full method.
- **Keyframes plus a mid-point frame:** this fixed the misses and gave identical scores on the clips in an early test whose output was not saved. The plan lists it as a speed option to measure again, not to build now, because the simpler version already beats the 10x target.

## Other methods tried

| Method | Recall | FPR | Verdict |
|---|---|---|---|
| FFmpeg `blackdetect` + `freezedetect`, default sensitivity | 25.2% | 0% | Finds no still or covered footage |
| Same, loosened by hand | 77.7% | 0.4% | Replaced by the tuned result, 90.1% at 1.13% |
| Packet sizes only, no decoding | 56% | 2% | Nearly free, but noise in dark footage inflates packets |

Both FFmpeg runs used a 9 s minimum length. The loosened settings were `pic_th=0.90`, `pix_th=0.15` and `freezedetect n=0.01`. They were tried once and not tuned. The tuned result is in the red-team section. No script recorded the original settings, but the logs match them.

## Synthetic tests

Expected outcomes were written down before the first run. The first run matched 16 of 17. White-out failed because white is stored as about 235, not 255, in some files. After making the cutoff follow the file's colour range, all 17 matched in version 1.

**Corrected on 2026-12-18.** This table was not run again on version 2. In the final version 16 of the 17 give the outcome below. White-out is now flagged as `frozen`, because a constant white picture does not change between samples and the freeze rule fires (decision 36). The shipped tool and the final prototype agree on this.

| Test | Expected | Result |
|---|---|---|
| Still for 10 s | flag | flagged, 100% covered (90% in version 1) |
| Still for 7 s | ignore | ignored |
| Black with a 4% light leak, a 10% leak, and a moving 10% leak | flag | flagged (3 tests) |
| Frozen, and frozen then re-encoded | flag | flagged as `frozen` (2 tests) |
| Still, with a bystander for 3 s, and one moving constantly | flag | flagged (2 tests) |
| Still, with a ticking clock, and with brightness flicker | flag | flagged (2 tests) |
| Dark sensor noise | flag | flagged |
| Camera moved once inside a dead span | flag | flagged |
| Overexposed and still | flag | flagged |
| Head sway with a working hand | ignore | ignored |
| White-out | ignore | ignored in version 1. **Flagged as `frozen` in the final version** |
| **Locked camera with a working hand** | flag | flagged. **Known limit:** this is active footage |

**The master doc design on the same tests.** I predicted it would flag 11 of the 17, meaning at least 80% of the span is covered. It managed only 1 of those 11.

- It missed the 10 s still entirely, because it trims 2 s or more from each end.
- On nine others, including both frozen tests and the 4% and 10% leaks, it covered 78% of the span, just under the bar.
- As predicted, it missed the moving light leak, the constant bystander and the flicker.

## Master doc claims

**Assumptions**

| Claim | Verdict | What we found |
|---|---|---|
| A1. 2 fps is enough for 10 s spans | Mostly confirmed | 41 of 42 spliced 10 s spans were found. No real span this short exists in the clips |
| A2. A per-clip noise floor sets stable thresholds | Wrong | See "Noise floor" |
| A3. Black means p95 under 24 and p50 under 12 | Wrong here | Typical p50 in black spans runs from 5 to 28. In the moving bag, the typical p95 is 67 to 103, depending on which frames are sampled |
| A4. Frozen frames repeat exactly | Wrong after re-encoding | 0 to 9% of sampled frames were identical. The change over 0.5 s was about 0.001, against 0.072 in the quietest real still |
| A5. Still means all cells near the floor, and local motion means hands | Wrong | The veto result above |
| A6. Bystanders are brief | Wrong | In clip 18 one sits in view for over two minutes |
| A7. The clock stays in a corner | Confirmed | The median cell ignores it, so no mask is needed |
| A8. Flicker is an overall brightness shift | Confirmed, synthetic only | Subtracting the median shift handles it |
| A9. Missing dead time costs more | A choice, not a measurement | Replaced by the 2% FPR limit |

**Theorems and design arguments**

| Claim | Verdict | Why |
|---|---|---|
| Boundary error is at most 0.5 s | Corrected | 0.5 s is the median. Smoothing adds more |
| A light leak over 5% defeats the percentile test | No longer relevant | The new design does not use that test |
| Grid and duty cycle separate still from steady, with 2.5% and 4.6% error | Wrong here | It relies on A5 and A6. The parameters behind the error rates were never written down |
| 5 s and 0.5 s comparisons are both needed | Corrected | 5 s is enough to find dead time. 0.5 s is used only to name `frozen` |
| A 4x3 grid is the best size | No clear difference | 4x3 and 6x8 score within 0.2 points |
| Every feature family is necessary | Not supported | The whole-frame average gets within about 1 point of the grid |
| Cheap stages should run first | Holds, with little at stake | Decoding is 94% of the cost, so the order of the analysis steps barely matters |
| No detector can beat the likelihood-ratio test | Standard theory, not measurable here | It needs the true distributions |
| 2 fps is the best rate | Weak | 1, 2 and 5 fps score within 0.4 points |
| Motion alone cannot settle every case | Confirmed | The locked-camera test |
| With 32 clips, certainty is about ±24 points | Confirmed | The formula holds. It is a worst case that assumes nothing about the data |
| 10x realtime allows 50 ms per second of video | Corrected | It allows 100 ms. 50 ms is the budget per sample at 2 fps |

**Outside sources.** 67 claims were checked against primary sources: 42 confirmed, 13 corrected and 12 could not be verified. These corrections matter most:

- MediaPipe Hands would not dominate the time budget, so cost was a poor reason to reject it. Its old Python interface has been removed.
- NVIDIA Cosmos filters motion on a GPU. Only HeyGen supports the "cheap CPU filter first" argument.
- FFmpeg's default black cutoff is 37.9 on standard-range video, not 25.5.
- PyAV's packages include the GPL libraries x264 and x265, so they are not a pure LGPL bundle. This matters if the code ships in a product.
- DINOv2 at about 140 ms per frame on a laptop CPU is confirmed. It would use the whole 10x budget at 1 frame per second.

**Could not be measured, and why**

- **Accuracy on the hidden set:** we have no access to it.
- **Speed on the evaluation machine:** unknown hardware.
- **Real frozen footage:** none was found in the 32 clips. That class rests on two synthetic tests.
- **MediaPipe's limits with gloves or low light:** we found no published source and no labelled data.
- **Published timings for other models and older tools:** they come from blogs or other hardware, and we did not run them.

## External benchmark

None fits. `BENCHMARK-HUNT.md` covers the candidates checked. HubEgo-100K could later test false positives on real head-worn work. Its paper says that off-head footage was removed, so it cannot test recall.
