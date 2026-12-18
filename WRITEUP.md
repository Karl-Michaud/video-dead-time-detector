# Write-up: finding dead time in head-worn video

The tool flags dead time on a CPU with classical signals. We maximised recall, the share of dead seconds flagged, with active FPR, the share of active seconds flagged, under 2%. On the 32 clips it finds 99.85% of dead seconds at 1.41% FPR, but wrongly flags 13.5% of low-light and 4.0% of steady-head test footage. These scores come from the clips the thresholds were chosen on. Tuned with each clip left out in turn, it scores 99.3 to 99.6% recall at 1.8 to 2.1% FPR, our best estimate for new footage, so the 2% limit may not hold there. [DECISIONS.md](DECISIONS.md) has the decision history, and [VALIDATION-REPORT.md](VALIDATION-REPORT.md) has the evidence.

The core idea is to ask whether the background moves. A worn camera always sways, even in steady-head work. Over 5 s, the median cell of a 6 by 8 grid typically changes by 3 to 34 grey levels in steady-head work, against 0.2 to 2.0 in still, black and covered footage. A hand, a bystander or the burned-in clock usually fills fewer than half the cells, so the median ignores it.

## What failed first

- **Local motion as a sign of work.** The first design let a few moving cells, taken as hands, veto "dead". Seated bystanders and flickering light leaks persist too, so the veto fired during 55 to 97% of dead time in five clips, and recall was 62%.
- **A noise floor per clip.** Many clips have no still moment, so the floor measured motion. Recall at 1% FPR fell from 97.6% to 55.8%.
- **Simple cutoffs.** Black was to mean a median brightness under 12, but a covered lens near a light reaches 34 to 78. Frozen was to mean identical frames, but only 0 to 9% of sampled frames in an encoded synthetic freeze were identical.
- **Existing signals.** FFmpeg's detectors and packet sizes score lower, as the speed table shows.

## The pipeline

1. Decode with PyAV, skip frames no other frame needs, and keep one 320 px brightness image per 0.5 s.
2. Compare each blurred sample with those 5 s before and after: subtract the overall brightness shift, skip blown-out cells, take the median cell, and keep the lower direction.
3. Tier 1 calls a change below 1.0 still and 10 or more moving. In between, Tier 2 tracks up to 200 points and calls the camera still if over 80% moved under half a pixel.
4. Repeat steps 2 and 3 with the light levels of the two samples matched. Without this, 20% flicker cut recall from 95% to 0%.
5. Flag dead footage that is not still. The bag rule flags 10 s of dark footage with almost no texture, such as a bag with light leaks. The noise rule flags footage that changes barely more over 5 s than over 0.5 s, such as grain on a covered lens. The freeze rule flags 5 s of near-zero change.
6. Join gaps of up to 2 s, keep spans of 8 s or more, join spans up to 10 s apart, and add 1 s at each end. No row is shorter than 10 s.

## Results

`tools/evaluate.py` scores each second, over 5,951 dead and 12,159 active seconds. Row 4 comes from the validation prototype, which matches the shipped tool on these clips.

| Scored against | Recall | Precision | F1 | Active FPR |
|---|---|---|---|---|
| Reviewed labels, strict | 99.85% | 97.20% | 98.51% | 1.41% |
| Reviewed labels, ±3.0 s | 99.95% | 97.55% | 98.73% | 1.22% |
| Reviewed, obstructed counted as dead | 98.02% | 97.20% | 97.61% | 1.41% |
| Blind labels, strict | 98.7% | 98.9% | 98.8% | 0.55% |

Recall is 99.81% on `still_dead` and 99.87% on `black`. No clip holds a real freeze, so `frozen` rests on synthetic tests only. No overexposed footage is flagged, and 97.46% of found dead seconds get the right label. An AI agent labelled every clip before any detector ran, and a human reviewed all 32 from those labels, so the review was not blind. A second agent labelled the clips blind, and row 4 scores only what it was sure of. The tool does not look for the 114 s of `obstructed` footage in clips 004 and 023, where something blocks the lens but the picture is not still, black or frozen. Row 3 counts it as dead.

## Speed

End to end on an Apple M5 Max (18 cores), the 5.07 h pack takes 626 s with one worker, which is 29 times realtime, and 65 s with 18 workers, which is 280 times. Decoding is about 90% of the prototype's time, so faster analysis code could gain 10% at most. GPU decoding is out, because the brief asks for CPU.

| Approach | Speed | Recall, FPR | Verdict |
|---|---|---|---|
| FFmpeg detectors, tuned | Not timed | 90.1%, 1.13% | Baseline |
| Packet sizes, no decoding | Not timed | 56%, 2% | Rejected |
| Version 1 without Tier 2 | Same decoding | 97.7%, 1.5% | Fallback |
| Version 1 with Tier 2 | 1.5 ms per Tier 2 check | 99.3%, 1.2% | Kept |
| Shipped tool, version 2 | 29x on one core, 280x on 18 | 99.85%, 1.41% | Shipped |
| Version 1 plus a hand detector | 10.2 ms per frame | Same, 145 s flagged, not 171 s | Rejected |
| Version 1, skipping all B-frames | 46x, not 29x | 95.8%, 0.6% | Rejected |
| Keyframes plus mid-points | About 1.3x faster | Unchanged, result not saved | Retest |

Rows 3, 4 and 7 have no 1 s extension. 46x and 29x are for decoding alone, on one thread at 1280x800. Boosted trees on the same signals, without tracking, scored 99.1% at 1.7 to 2.0% with each clip left out, against 99.56% at 1.84% for version 1.

## Failures and next steps

- **Dim work.** Four dark clips hold 146 of the 171 wrongly flagged seconds. With each clip left out of tuning, 15.8 to 21.5% of dim footage is flagged. A bag texture threshold of 0.6 would cut the fitted 13.5% to 8.2% but miss 5 s more, so we kept 0.7.
- **Steady-head work.** On the same test, 5.9 to 6.8% is flagged, and active footage from a locked mount looks put down. A hand detector is the next step, but it is untested in low light.
- **Obstructed footage.** Flagging 10 s without a visible hand would discard 44% of kept footage. A small learned model may work, but two clips are too few to test one.
- **Motion that defeats the median.** Shaking surfaces, people across half the view and a camera nudged every 6 s hide dead time. Work of 10 s or less between dead spans is lost.
- **New cameras.** Tuned on camera B and scored on camera A, FPR was 2.6 to 3.2%.
