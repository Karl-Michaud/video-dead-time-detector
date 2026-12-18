# Write-up: finding dead time in head-worn video

The tool uses classical signals on a CPU. We maximised recall, the share of dead seconds flagged, with active FPR, the share of active seconds flagged, under 2%. On the 32 clips that set its thresholds, it finds 99.85% of dead seconds at 1.41% FPR, but wrongly flags 13.5% of low-light and 4.0% of steady-head work. On clips left out of tuning, it scores 99.3 to 99.6% recall at 1.8 to 2.1% FPR, our best estimate for new footage. [DECISIONS.md](DECISIONS.md) and [VALIDATION-REPORT.md](VALIDATION-REPORT.md) hold the details.

## Signal design

The tool asks whether the background moves, because a worn camera always sways, even in steady-head work. Over 5 s, the median cell of a 6 by 8 grid typically changes by 3 to 34 grey levels in steady-head work and 0.2 to 2.0 in still, black and covered footage. A hand, a bystander or a burned-in clock usually fills under half the cells, so the median ignores it. After blur and the 320 px downscale, sensor noise in still footage moves the median cell 0.13 to 0.93 grey levels over 0.5 s, under the 1.0 still threshold.

1. Decode with PyAV, skipping frames no other frame needs. Keep a 320 px brightness image every 0.5 s.
2. Compare each blurred sample with those 5 s before and after, ignoring the overall brightness shift and blown-out cells. Keep the lower median-cell change.
3. Below 1.0 is still, and 10 or more is moving. In between, Tier 2 tracks points and calls the camera still if over 80% moved under half a pixel.
4. Repeat with the light levels of the two samples matched. Without it, 20% flicker cuts recall from 95% to 0%.
5. Also flag 10 s of dark footage with almost no texture (bags, even with light leaks), a 5 s change barely above the 0.5 s change (grain on a covered lens), and 5 s of near-zero change (freezes).
6. Join gaps of up to 2 s, keep spans of 8 s or more, join spans up to 10 s apart, and add 1 s at each end. No row is under 10 s.

Earlier ideas failed. A veto by a few moving cells, taken as hands, fired in 55 to 97% of dead time in five clips, because bystanders and light leaks persist too. A noise floor per clip cut recall at 1% FPR from 97.6% to 55.8%. A black cutoff at brightness 12 missed covered lenses at 35 to 77. A freeze test that looked for identical frames failed too: only 0 to 9% of frames in an encoded synthetic freeze were identical.

## Results

`tools/evaluate.py` scores each second, with strict boundaries.

| Scored against | Recall | Precision | F1 | Active FPR |
|---|---|---|---|---|
| Reviewed labels | 99.85% | 97.20% | 98.51% | 1.41% |
| Reviewed, obstructed counted as dead | 98.02% | 97.20% | 97.61% | 1.41% |
| Blind labels | 98.7% | 98.9% | 98.8% | 0.55% |

Recall is 99.81% on `still_dead` and 99.87% on `black`. No clip holds a real freeze, so `frozen` rests on synthetic tests only. No overexposed work is flagged, and 97.46% of found dead seconds get the right label. An AI agent labelled every clip before any detector ran, and a person reviewed all 32 from those labels, so the review was not blind. Row 2 adds 114 s of `obstructed` footage, blocked but not still, black or frozen, which the tool does not look for. Row 3 scores the validation prototype, which matches the shipped tool, on a second agent's blind labels where it was sure.

## Speed against accuracy

On an Apple M5 Max (18 cores), the 5.07 h of development clips takes 626 s with one worker (29x realtime) and 65 s with 18 workers (280x).

| Approach | Speed | Recall, FPR | Verdict |
|---|---|---|---|
| FFmpeg detectors, tuned | Not timed | 90.1%, 1.13% | Baseline |
| Packet sizes | No decoding, nearly free | 56%, 2% | Rejected |
| Version 1 without Tier 2 | Same decoding | 97.7%, 1.5% | Fallback |
| Version 1 with Tier 2 | 1.5 ms per Tier 2 check | 99.3%, 1.2% | Kept |
| Version 2 | 29x, or 280x with 18 workers | 99.85%, 1.41% | Shipped |
| Version 1 plus hand detector | 10.2 ms per frame | Same recall, 145 s wrongly flagged, not 171 | Rejected |
| Version 1, skipping all B-frames | Decoding 46x, against 29x | 95.8%, 0.6% | Rejected |
| Boosted trees, no tracking | Not timed | 99.1%, 1.7 to 2.0% on left-out clips | Rejected |

Only the shipped row is timed end to end. The B-frames row times decoding alone, on one thread at 1280x800. Rows 3, 4 and 7 have no 1 s extension.

## Failures and next steps

- **Dim work.** On left-out clips, 15.8 to 21.5% of dim footage is flagged. A bag texture threshold of 0.6 would cut the fitted 13.5% to 8.2% but miss 5 s more.
- **Steady-head work.** On left-out clips, 5.9 to 6.8% is flagged, and active footage from a locked mount looks put down. A hand detector is the next step, untested in low light.
- **Obstructed footage.** Flagging 10 s without a visible hand would discard 44% of kept footage. Two clips are too few to test a small learned model.
- **Motion that defeats the median.** Shaking surfaces, people across half the view and a camera nudged every 6 s hide dead time.
- **New cameras.** Tuned on the camera with a burned-in clock and scored on the other, FPR was 2.6 to 3.2%.
