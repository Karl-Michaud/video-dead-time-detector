# Write-up: finding dead time in head-worn video

`deadtime` flags stretches of 10 s or more in which a head-worn camera is put down (`still_dead`), covered or in a bag (`black`), or frozen (`frozen`). It uses classical signals on a CPU. The brief puts missed dead time first, so I aimed for the highest recall at a low active FPR, the share of active seconds flagged. I built the tool on the 32 development clips (5.07 h) and measured it on 106 unseen clips (98.3 h) that came after the first version. Two later rules were chosen with those clips in view, so they are not a clean test of the final version.

| Per second, strict | Development, first | Development, final | Unseen, first | Unseen, final |
|---|---|---|---|---|
| Recall (dead seconds missed) | 99.85% (9 s) | 99.87% (8 s) | 98.34% (342 s) | 99.33% (139 s) |
| Active FPR (active seconds flagged) | 1.41% (171 s) | 1.91% (232 s) | 0.44% (1,455 s) | 0.44% (1,455 s) |
| Precision | 97.20% | 96.24% | 93.30% | 93.36% |
| Right label, found dead seconds | 97.46% | 98.67% | 85.24% | 96.64% |

The development clips hold 5,951 dead and 12,159 active seconds, and the unseen clips 20,609 and 332,096.

## Method: ask whether the background moves

My first design read motion in a few grid cells as hands at work. That veto fired in 55 to 97% of the dead time of five clips, because bystanders and light leaks move too. The working design asks whether the background moves. A worn camera sways even when the head is held steady, and a put-down camera does not.

1. **Core signal.** Every 0.5 s, compare a blurred 320 px brightness image with those 5 s before and after on a 6 by 8 grid, without the overall brightness shift and blown-out cells. The median cell's change is typically 3 to 34 grey levels in steady-head work and 0.2 to 2.0 in still, black and covered footage. A hand, a bystander or a burned-in clock fills under half the cells, so the median ignores it.
2. **Point tracking.** A change below 1.0 is still, and 10 or more is moving. In between, point tracking decides, and the camera is still if over 80% of points move under half a pixel in 5 s.
3. **Noise and light.** Sensor noise moves the median cell by 0.13 to 0.93 grey levels, under the 1.0 line. A second comparison matches the light levels first. Without it, 20% flicker cut recall from 95% to 0%.
4. **Bags, grain and freezes.** A camera in a bag moves, so the bag rule calls 10 s of dark footage with almost no texture dead, light leaks included. A 5 s change barely above the 0.5 s change is grain on a covered lens. 5 s of almost no change is a freeze.
5. **Segments.** Join gaps of up to 2 s, keep spans of 8 s or more, join spans up to 10 s apart, and add 1 s at each end. No row is under 10 s.

## How I checked that it is right

- **Labels made before the detector.** An AI agent labelled the 32 development clips before any detector ran, and I reviewed every clip. A second agent's blind labels agree with mine on 99.8% of the seconds where both were sure.
- **Red team.** Two rounds of agents that could report only what a run showed found about 28 wrong figures and a 1 fps bug, all fixed.
- **Shipped code.** Each module of the first build matched the validation prototype array by array on all 32 clips. The growth and naming rules were checked by tests, an independent brute-force rewrite on about 5,000 random cases each, and byte-identical reruns. 115 tests run without any clip.
- **Unseen labels.** I reviewed all 106 clips in a timeline editor, starting from the first version's 118 intervals, and corrected, deleted or added intervals. AI reviewers re-checked the 51 intervals in my labels and the 59 I deleted, and a sweep of all 98.3 h at one frame per 3 s found no dead stretch the labels had missed. Labels that start from the tool's output can lean toward it. The sweep checks for missed stretches, and the re-check of every interval checks boundaries and types.

## Why CPU only, and what made it fast

The brief asks for CPU at 10x realtime or more, and a Stage-0 filter over thousands of hours should be cheap and run anywhere. Classical signals reach 99.87% recall on the development clips, and no learned option I tried raised recall. Decoding is about 90% of the CPU time, so the tool decodes less. It skips frames that no other frame needs, keeps two 320 px brightness images per second, tracks points only around the 8.4% of samples that are unclear (13.9% of samples in all), and runs one single-threaded worker per core. On an Apple M5 Max (18 cores, 64 GB), the 5.07 h of development clips take 603.4 s with one worker (30x realtime) and 61.5 s with 18 (297x, median of 3 runs). The 98.3 h of unseen clips take 1,361 s with 18 workers (260x).

| Approach | Speed | Recall, active FPR, development clips | Verdict |
|---|---|---|---|
| FFmpeg detectors, tuned | Not timed | 90.1%, 1.13% | Baseline |
| Packet sizes only | No decoding | 56%, 2% | Rejected |
| Background change only | Same decoding | 97.7%, 1.5% | Fallback |
| Plus point tracking | 1.5 ms per check | 99.3%, 1.2% | Kept |
| Plus a hand detector | 10.2 ms per frame | Same recall, 145 s flagged, not 171 | Rejected |
| Skip all B-frames | Decoding 46x, not 29x | 95.8%, 0.6% | Rejected |
| Boosted trees | Not timed | 99.1%, 1.7 to 2.0% on left-out clips | Rejected |
| Final version | 30x, 297x on 18 workers | 99.87%, 1.91% | Shipped |

Rows 3, 4 and 6 come from the prototype without the 1 s extension, and row 6 times decoding alone.

## First version against final version

The unseen clips showed two faults that the development clips hid. No rule fired on 91% of the seconds the first version missed there. They were the edges of dead stretches, where the camera settles or a hand reaches in, and flicker gaps inside them. So the final version grows each dead stretch over its calm neighbours, with background change under 3.0, when the calm run holds 8 s of stillness. Brightness alone also named dim but visible put-down scenes `black`, such as 38 minutes of a camera on a dim floor. The final version names a stretch `black` only when it also shows no detail.

I compared rule variants on saved measurements of both sets. In 40 splits, I picked settings on a random half of the unseen clips plus the development clips and scored the other half. Growth at 3.0 was part of the picked setting in 33 of 40. Requiring bag-rule flags to last 90 s cut wrongly flagged unseen seconds by two thirds. It also dropped three real dead stretches and lowered held-out recall in 13 of 40 splits, so I rejected it.

I believe the final version is the strongest because it misses the fewest dead seconds. On the unseen clips it misses 139 s instead of 342 s at the same 0.44% FPR, and it names 96.64% of found dead seconds correctly instead of 85.24%. Growth only adds flagged time, so its risk is false flags. It added none on the unseen clips, and 61 s on the development clips. All 61 s are steady-head work in clip 012, where growth joined three of the first version's four short flags, so steady-head FPR rises from 4.04% to 9.08%. The 203 s gained on the unseen clips come from 7 clips, 130 s of them from one. I chose the values with those clips in view, so they are no longer a clean test. The naming thresholds have no held-out check.

## Where it fails, and what comes next

- **Dim work taken for a bag.** 70 of the 107 rows on the unseen clips hold no dead time. 59 are intervals I deleted outright, which the reviewers described as phone use in dim light, work under a car or dashboard, dim work with hands or arms visible, or a worn camera pointed at the floor. Without the bag rule, the unseen clips would have 462 wrongly flagged seconds instead of 1,455, but 144 more missed. Development recall would fall from 99.87% to 96.14%, because real footage in a bag moves.
- **Dim and steady-head work.** On the development clips, which set the thresholds, the tool flags 13.54% of dim and 9.08% of steady-head work. With thresholds tuned without the clip being scored, the first version flagged 15.8 to 21.5% and 5.9 to 6.8%.
- **A perfectly still wearer** looks like a camera on a shelf. None of the 52 s of idle wearers in the development clips is flagged.
- **Naming.** A put-down camera in a scene too dark to show detail is named `black`.
- **Not covered.** The tool does not look for obstructed footage. No `frozen` label appeared on either set, so the freeze rule rests on synthetic tests.
- **Next.** A darkness baseline per clip, so that dark is judged against that camera and scene. Then a small learned hand or object check on the short dark candidates only, so the cost stays low.
