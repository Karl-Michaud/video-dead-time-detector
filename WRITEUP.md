# Write-up: finding dead time in head-worn video

## What it does and how well

`deadtime` flags stretches of 10 s or more in which a head-worn camera is put down (`still_dead`), covered or in a bag (`black`), or frozen (`frozen`). We aimed for the most recall at under 2% active FPR. On the 32 development clips, which set the thresholds, it finds 99.85% of dead seconds at 1.41% active FPR (98.02% if obstructed footage counts as dead), but flags 13.54% of dim work and 4.04% of steady-head work. On 106 unseen clips (98.3 h), run unchanged, it found about 99.0% of dead time at about 0.43% active FPR and 92.3% precision. AI agents reviewed that run from still frames. The author's review of the video is in progress.

<!-- UNSEEN-FIGURES -->

## Method: ask whether the background moves

A worn camera always sways, even with the head held steady. A put-down camera keeps its background locked. Our first design read motion in a few cells as hands at work. That veto fired in 55 to 97% of the dead time of five clips, because bystanders and light leaks persist too.

1. **Core signal.** Every 0.5 s, compare a blurred 320 px brightness image with those 5 s before and after on a 6 by 8 grid, without the overall brightness shift and blown-out cells. Keep the median cell's change in the quieter direction. It is typically 3 to 34 grey levels in steady-head work and 0.2 to 2.0 in still, black and covered footage. Hands, bystanders and the burned-in clock fill under half the cells, so the median ignores them.
2. **Tier 2.** Below 1.0 is still and 10 or more is moving. In between, the tool tracks up to 200 points over 5 s, and over 80% moving under half a pixel means still. That raised recall at 1% FPR on these samples from 23% to 64%.
3. **Noise and light.** Sensor noise moves the median cell by 0.13 to 0.93 grey levels over 0.5 s, under the 1.0 line. A noise floor per clip cut recall at 1% FPR from 97.6% to 55.8%. Without matching the light levels of the two images, 20% flicker cut recall from 95% to 0%. Counting blown-out cells made sunlit work look still and raised FPR from 1.8% to 7.6%.
4. **Bags, grain and freezes.** A camera in a bag moves, so 10 s of dark footage with almost no texture is dead, light leaks included. A 5 s change barely above the 0.5 s change is grain on a covered lens. 5 s of almost no change is a freeze.
5. **Segments.** Join gaps of up to 2 s, keep spans of 8 s or more, join spans up to 10 s apart, and add 1 s at each end, where most missed seconds sat. No row is under 10 s.

## Why CPU only, and what made it fast

The brief asks for CPU at 10x realtime or more. Decoding is about 90% of the CPU time, so speed comes from decoding less. The tool skips frames that no other frame needs (1.4 to 1.7 times faster, same scores), samples twice a second at 320 px in brightness only, tracks points only on ambiguous samples, and runs one single-threaded worker per core. On an Apple M5 Max with 18 cores, the 5.07 h of development clips take 625.8 s with one worker (29x realtime) and 65.3 s with 18 (280x). One core is three times the target, so no GPU is needed. The 98.3 h unseen set took about 1,200 s with 18 workers, about 295x, while also writing review images.

<!-- UNSEEN-FIGURES -->

## How we checked it is right

- **Labels.** An AI agent labelled all 32 clips before any detector ran, and a person reviewed every clip, starting from those labels. A second agent's blind labels agree on 99.8% of the seconds where both were sure, and on them the tool finds 98.7% at 0.55% FPR.
- **Left-out clips.** Each clip, scored with constants tuned on the other 31, gives 99.3 to 99.6% recall at 1.8 to 2.1% FPR. On random halves, FPR passed 2% in 42% of splits.
- **Two independent red-team rounds.** Round 1 found about 15 wrong numbers and an unfair FFmpeg baseline. Round 2 found 13 more wrong claims and a bug that flagged 99 to 100% of active footage at 1 fps. All were fixed.
- **17 synthetic cases.** 16 match outcomes written first, and white-out is `frozen` by design.
- **Shipped code.** All four modules matched the validation prototype on all 32 clips, and 104 tests pass. A clean install and every timed run wrote a byte-identical `predictions.csv`.
- **106 unseen clips,** run unchanged after the design was frozen.

## Version 1, version 2, and why we ship version 2

Round 1 broke version 1 on flicker, grain, short bags, freezes and camera B's bright clips. Version 2 adds light matching, grain and freeze rules, longer joins, a shorter bag window, and a lower blown-out cutoff.

| Recall, active FPR, from `VALIDATION-REPORT.md` | Version 1 | Final version |
|---|---|---|
| Reviewed labels, all 32 clips | 99.55%, 1.41% | 99.85%, 1.41% |
| Blind labels, all 32 clips | 98.1%, 0.56% | 98.7%, 0.55% |
| Left-out clips, five thresholds retuned | 99.41%, 1.92% | 99.61%, 1.83% |
| Left-out clips, every constant retuned | 99.55%, 1.85% | 99.27%, 2.06% |

On our clips only the longer join changes the score, from 27 s missed to 9 s, with the same 171 s wrongly flagged. Each other change fixes a failure the brief names in real encoded files. The cost is that work of 10 s or less between dead spans is lost. With every constant retuned on left-out clips, version 1 is about as good, so the gain is unproven on new footage. We ship version 2 since it catches more of what the brief names, with no more false positives on our clips.

FFmpeg's own detectors, tuned, reach 90.1% recall at 1.13% FPR. Boosted trees on the same signals reach 99.1% at 1.7 to 2.0% on left-out clips, against 99.56% at 1.84% for version 1.

## Where it fails, and what comes next

- **Development clips.** A locked mount looks put down, and obstructed footage is not detected. Tuned on camera B and scored on camera A, FPR was 2.6 to 3.2%.
- **Unseen clips.** 1,290 of the 1,417 wrongly flagged seconds were dim but visible work labelled `black`: under a lifted car, in dim elevators, phone use in a dim room, and dim cleaning. 127 s were a wearer standing still. Most missed time was gaps inside one unchanged dead scene, such as a bag with a light fading in and out, and intervals that start or end 5 to 25 s short. Seven correct flags had the wrong type. No `frozen` label appeared, so `frozen` rests on synthetic tests only.

<!-- UNSEEN-FIGURES -->

Next come three untested ideas: a check for a lit, moving region inside a dark picture, bridging gaps inside one unchanged scene, and detecting an obstructed lens.
