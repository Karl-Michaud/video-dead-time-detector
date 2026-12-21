# Implementation plan

> **This plan describes the first version, not the shipped tool.** The shipped tool differs in two rules, both in `DECISIONS.md`. Decision 38 grows each dead stretch over its calm edges, before step 9 joins dead slots into spans. Decision 39 changes the `black` test in step 10 from brightness below 45 to brightness below 70 and texture below 1.0. `README.md`, `deadtime/rules.py` and `DECISIONS.md` describe the shipped tool, and `README.md` has its scores.

**Status: built. The design was approved and frozen on 2026-12-18, and the build followed the order below, as changed by decision 33.**

Frozen means no new rules and no threshold changes. Only bugs get fixed from here. More tuning on the same 32 clips would raise our scores without showing that the tool does better on new footage.

Deadline: December 22. The evidence for every choice is in `VALIDATION-REPORT.md`, and the reasoning is in `DECISIONS.md`.

## Approach

Build approach A, the classical two-tier cascade, with a different core signal from the master doc (the original private design document). This is **version 2**, after a red-team review on 2026-12-17 broke version 1 in several ways. A second round then found and fixed one serious bug in version 2 (decisions 28 to 30).

All 32 clips, Karl's reviewed labels, strict boundaries:

| Version | Recall | FPR | Missed | Wrongly flagged |
|---|---|---|---|---|
| Version 1 | 99.55% | 1.41% | 27 s | 171 s |
| **Version 2 (build this)** | **99.85%** | **1.41%** | 9 s | 171 s |
| FFmpeg's own detectors, tuned on these clips | 90.1% | 1.13% | | |

**What to expect on new footage.** These scores come from the clips the thresholds were fitted on. Three checks are more honest:

- **Other labels:** against labels made blind by a separate agent, version 2 finds 98.7% of the dead time that agent was sure of, at 0.55% FPR.
- **Resampling the 32 clips:** the 95% range is 99.7 to 99.96% recall and 0.4 to 2.6% FPR.
- **Leaving out the clip being scored:** with the five fitted thresholds retuned each time, 99.6% recall at 1.8% FPR. With every constant retuned, 99.3% at 2.1%. **This is our best guess for new footage: 99.3 to 99.6% recall at 1.8 to 2.1% FPR.**
- **Random halves:** tuned on 16 clips and scored on the other 16, FPR went over 2% in 42% of splits.

So the 2% limit may not hold on new footage. When every constant is retuned, version 1 does slightly better than version 2 (99.55% at 1.85%), so the gain on these clips is not proof of a gain on new ones. All of these checks use the same 32 clips.

## Pipeline

For each clip, in this order. The exact details are in the next section.

1. **Decode** with PyAV, one thread per clip, skipping frames no other frame needs (`skip_frame = NONREF`).
2. **Sample** the first frame in each 0.5 s slot, using frame timestamps. Keep only the brightness plane, 320 px wide.
3. **Measure** each sample on a grid of 6 rows by 8 columns:
   - median cell brightness
   - median cell texture, the average difference between neighbouring pixels
   - share of blown-out pixels per cell
4. **Background change:** difference against the sample 5 s earlier, minus the median shift, averaged per cell. Take the median over cells that are not blown out. With fewer than 4 usable cells, treat the sample as moving. Measure it twice: as it is, and after matching the light level of the two samples.
5. **Look both ways:** for each of the two measures, take the lower of the 5 s back and 5 s ahead values, then a rolling 60th percentile over 5 s.
6. **Tier 1:** below 1.0 is still, 10 or more is moving, and anything between goes to Tier 2.
7. **Tier 2:** track up to 200 points across the 5 s before and the 5 s after, and take the higher share of points that moved under half a pixel. Smooth it with a 5 s rolling median. It is still if the result is above 0.8. With too few points to track, it is still if the change is below 2.0. For the light-matched measure, track on light-matched samples. A sample is still if either measure says so.
8. **Three more ways to be dead:**
   - **Bag rule:** the 10 s rolling median texture is below 0.7 and brightness is below 60.
   - **Noise rule:** the 5 s change is below 4 and less than 1.15 times the 0.5 s change. Both are the plain measure, not the light-matched one. The picture then differs by noise only, not by movement that builds up.
   - **Freeze rule:** the 5 s rolling median of the whole-frame change over 0.5 s is below 0.02.
9. **Segments,** in this order:
   1. Join gaps of up to 2 s.
   2. Drop spans under 8 s.
   3. Join the remaining spans if the gap between them is 10 s or less, so a nudged camera gives one span.
   4. Round the clip's duration down to one decimal. Extend each span by 1 s at both ends, within the clip.
   5. Stretch any span at the clip's start or end that is still under 10 s inward to 10 s.
   6. Join any spans that now touch or overlap.
10. **Label** each segment:
    - `black` where the 30 s rolling median brightness is below 45
    - otherwise `frozen` if the median whole-frame change over 0.5 s is below 0.02, and `still_dead` if not
    - a segment that changes from one to the other is split there, if both parts last at least 10 s

### Exact details

These come from the validation prototype. Changing them would change the scores.

| Step | Detail |
|---|---|
| Resize | Width 320, height `2 * round(160 * H / W)`, area averaging |
| Pixel format | Use the brightness plane directly for 8-bit video. Convert anything else to 8-bit first |
| Colour range | Full range only if the file says so. It only sets the blown-out cutoff. Do not rescale pixel values |
| Empty 0.5 s slots | Repeat the previous sample. For the freeze rule and the `frozen` label, a slot with no new frame keeps the last measured 0.5 s change. Only after more than 2 s without a new frame does the change count as 0. Without this, active footage at 1 to 4 frames per second was flagged as frozen |
| Time zero | The stream's start time, not zero. Some files start at a later timestamp, which would shift every span |
| Grid cells | Resize to 8 by 6 with area averaging |
| Blur | Gaussian 3x3 on 8-bit values, for background change, texture and whole-frame change. Brightness, blown-out share and tracking use the unblurred frame |
| Light matching | Over cells not blown out (for tracking: cells with a mean brightness under 225), fit one gain: the median ratio of cell brightness differences from the median cell, using the half of the cells that differ most. Limit it to 0.5 to 2. Use 1 if no cell differs by 4 grey levels |
| Noise rule | The 0.5 s change is the same per-cell measure over one sample, then a rolling 40th percentile over 11 samples |
| Texture | Horizontal neighbours only, averaged per cell, then the median cell |
| Median shift | Truncated to a whole number in the plain measure, not in the light-matched one |
| Blown-out cell | Skipped if it is blown out in either of the two frames |
| Rolling windows | 11 samples for change, Tier 2 and freezes, 21 samples for texture, 61 samples for the label's brightness |
| Samples sent to Tier 2 | Ambiguous samples, plus 6 on each side so the smoothing has data |
| Point detection | `goodFeaturesToTrack`, quality 0.01, minimum distance 7. Points come from the earlier of the two frames. Fewer than 12 points counts as too few, stored as a share of -1 before smoothing |
| Point tracking | Window 15x15, OpenCV `maxLevel=3`. Keep points that return to within 1 px when tracked back. If none do, the share is 0 |
| Sample to time | Sample `i` covers `i * 0.5` to `(i + 1) * 0.5` seconds |

### Edge cases

| Case | Behaviour |
|---|---|
| Truncated file | Stop at the last decoded frame, not at the length in the header. Otherwise the repeated last sample would look frozen |
| Damage in the middle of a file | Skip packets that cannot be decoded, carry on, and print one warning per file on stderr |
| Long gap between frames mid-file | Repeats the last picture, so it counts as frozen |
| Clip shorter than 10 s | No segments |
| First and last 5 s | Only one of the two comparisons exists, so use that one |
| Rotation metadata | Ignored. A 90 degree turn changes texture, because it uses horizontal neighbours only. On five clips it changed the bag rule on up to 8% of samples, and changed which active footage is flagged. A 180 degree turn changes nothing |
| No video stream or zero length | Reported on stderr like an unreadable file |

### Thresholds

The first five were fitted on all 32 clips, aiming for 1.5% FPR with the extension. The rest are set by reasoning or by the red-team tests.

| Name | Value | Evidence |
|---|---|---|
| Still below | 1.0 | Recall and FPR move by under 0.1 points from 0.5 to 1.5 |
| Moving above | 10 | 99.53% recall at 5, and 99.85% from 7.5 to 15 |
| Points that stayed put | 0.8 | FPR rises to 2.3% at 0.4. Recall drops to 99.6% at 0.9 and 98.5% at 0.95, so do not raise it |
| Change limit with too few points | 2.0 | From 1 to 4, recall stays between 99.5 and 99.6% (version 1) |
| Bag texture | 0.7 | The real trade-off. At 0.6: 99.76% recall and 1.07% FPR, with dim footage at 8.2%. At 0.8: 99.92% and 1.68%. 0.65 to 0.75 is the flattest stretch, and the brief puts recall first |
| Bag window | 10 s | Was 30 s, which missed short bag spans. On the clips, 6 to 20 s moves recall by under 0.1 points |
| Noise ratio | 1.15 | 1.05 to 1.3 gives the same score on the clips |
| Longer join | 10 s | 8 s misses 19 s and 10 s misses 9 s. 12 s adds 9 s of false positives. Rests on 5 gaps in clips 016, 018, 021 and 023 |
| Bag brightness | 60 | Recall stays between 99.82 and 99.87% from 45 to 90 |
| Minimum length | 8 s | Found 167 of 168 spliced spans of 10 to 15 s. No extra false positives on the clips |
| Extension at each end | 1 s | Removes 8 of 17 missed seconds for 31 s of extra false positives. A better trade than loosening any threshold |
| Blown-out pixel | 250 full range, 215 otherwise | Camera B's brightest 0.1% of pixels sit at 204 to 227. At 230, bright clips shown at its levels were wrongly flagged for up to 191 s in version 1. At 215, 0 s |
| Blown-out cell | 30% of its pixels | 10 to 60% gives the same score. Without the rule, FPR is 3.0% (version 1) |
| Frozen | 0.02 | Between 0.001 (synthetic freeze) and 0.072 (quietest real still) |
| Black label | 45 | Only affects the label. Bags and dark spans measure 5 to 28, covered lenses 35 to 77. 97.5% of found dead seconds get the right class |

## Command and output

```
pip install .
python -m deadtime /path/to/clips --out predictions.csv
```

- `--workers N` is the only other option. It defaults to the number of CPU cores, or the number of clips if that is smaller.
- The output header is `clip,start_s,end_s,label`, sorted by clip then start, with one decimal place. Example: `clip_001.mp4,141.0,402.0,still_dead`.
- Every row satisfies 0 ≤ start < end ≤ duration and lasts at least 10.0 s. Clips with no dead time are left out.
- The command prints video length, wall-clock time, speed and worker count at the end.
- A file that cannot be read is named on stderr. The other clips still run, and the exit code is 1.

## Labels

Every row in `predictions.csv` says which kind of dead time it is. The README and write-up define the labels like this:

| Label | Meaning |
|---|---|
| `still_dead` | Camera put down or left somewhere. The background is locked in place, even if people move in front of it |
| `black` | Lens covered, face-down in the dark, or inside a bag or pocket, including bags with light leaks |
| `frozen` | The video repeats the same picture |

- **The main tool finds these three and nothing else.** They are the brief's own types.
- **A dead span starts when the footage becomes still, black or frozen, and ends when that stops.** Partly blocked seconds at the edges are not added. Clip 004 is `black` from 2:14.5, when the view goes dark.
- **Obstructed footage is in the labels but not detected.** This is footage of 10 s or more with nothing usable in it that is not still, black or frozen. Clips 004 and 023 have 114.5 s of it. Finding it is a follow-up, described below.
- **Accuracy:** 97.5% of found dead seconds get the right one of `still_dead` and `black`. The errors are covered lenses near a light, which come out as `still_dead`. `frozen` is tested on synthetic video only.
- **Scoring:** `tools/evaluate.py` reports every metric in the brief: recall, FNR, precision, F1 and active FPR, strict and with ±3.0 s tolerance. It also gives recall per label, FPR on steady-head, low-light and overexposed footage, and recall with and without the obstructed spans. The main score covers the three types.

## Repository

```
README.md               install, run, results, limits
WRITEUP.md              the 1 to 2 page write-up
DECISIONS.md            decision history, linked from the write-up
VALIDATION-REPORT.md
BENCHMARK-HUNT.md
predictions.csv         output for the 32 clips
labels.csv              reference labels: made by an AI agent, reviewed by a person
pyproject.toml          pinned: av, opencv-python-headless, numpy, scipy
deadtime/
  __main__.py           command line, workers, CSV
  decode.py             video file to samples
  signals.py            samples to change, texture, brightness, tracking
  rules.py              signals to labelled segments, and all thresholds
  types.py              data shapes passed between modules
tools/evaluate.py       scores predictions.csv against labels.csv
tests/
```

- Needs Python 3.12 or later, because PyAV does.
- No clips or clip images go in the public repo, because they show identifiable people.
- The validation scripts stay outside the repo. The detector is written fresh, not copied from them.

## Tests

| Test | Proves |
|---|---|
| `rules.py` on hand-made signals | Gap joining, the 8 s minimum, the 1 s extension, label choice and splitting, spans touching the start and end, no row under 10 s |
| The 17 synthetic cases, generated during the test | Same outcomes as the validation report |
| Command on a temporary folder | CSV format, omitted clips, one broken file does not stop the run |
| Odd files: every row of the edge case table, plus uneven frame timing, 10-bit video, H.265, VP9, and 1, 2, 3, 15 and 60 fps. Active footage at 1 to 3 fps must not be flagged | Valid output and the behaviour listed there |

**Done means** all of these hold:

1. Tests pass.
2. One command on the 32 clips writes a valid `predictions.csv`.
3. `tools/evaluate.py` gives 99.85% recall and 1.41% FPR on the reviewed labels, within 0.2 points each. Any larger gap is explained before continuing.
4. Two runs give identical files.
5. An agent that did not write the code has run it from a clean install and read the full diff.

## Build order

1. Package and command line, with the version 1 rules and no Tier 2. Version 1 is the pipeline above with a blown-out cutoff of 230, a 30 s bag window, joins of up to 2 s only, and without light matching, the noise rule and the freeze rule. Check: 95.8% recall at 0.8% FPR on the original labels, before the extension.
2. Tier 2 and the extension. Check: 99.55% recall at 1.41% FPR on the reviewed labels.
3. The version 2 changes, including the low frame rate fix. Check: 99.85% at 1.41%, and the red-team stress table.
4. Tests and odd files.
5. Full benchmark on the 5-hour pack, then `predictions.csv`.
6. README and write-up.
7. Independent review, then final fixes.

Each step is its own pull request.

**Changed on 2026-12-18 (decision 33):** steps 1 to 3 are built as four modules in parallel, each checked against the validation prototype on all 32 clips. Steps 4 to 7 stand.

Steps 1 to 6 are done. Step 7 is the final review.

## Follow-ups, only if time allows

Nothing here starts until the main tool is finished, reviewed and ready to hand in.

### 1. Detect obstructed footage

- **What it adds:** rows labelled `obstructed` for stretches of 10 s or more with nothing usable in view.
- **Next to a dead span:** an obstructed stretch right before or after a span the main tool already found is added to that span, whatever its length. In clip 004 this would move the first `black` start from 2:14.5 to about 2:11.
- **Short and on its own:** under 10 s with normal footage on both sides is kept.
- **What we know so far:** the blind labels also call clip 004's stretch dead, but they do not flag the two in clip 023. Two simple rules fail. Flagging 10 s or more without hands loses 44% of the footage we keep. Flagging views filled by one smooth surface loses about 7.5%. A small learned model is the likely route.
- **Check before including it:** it must find the labelled stretches and keep active FPR within the 2% limit. With only two clips showing it, we need more examples before trusting any result. If it fails, the write-up reports it as a known gap.

### 2. Rank the kept footage

- **What it does:** a separate command that scores kept footage by how likely it is to show hands at work. It never changes `predictions.csv` or deletes anything.
- **Check before including it:** Karl labels a small set of useful and idle stretches, and the ranking must clearly separate them.

### 3. Speed options, tracked but not planned

Decoding takes about 90% of the processing time, so only decoding fewer frames gives a real gain. The shipped tool runs at 29x realtime with one worker and 280x with 18 (decision 37), against the brief's 10x.

- **Keyframes plus one frame between them.** About 1.3x faster in an early test with the same scores. No result was saved, so both must be measured again. It changes which frames the tool sees, so accuracy needs a full re-test. Keyframes alone are not enough: they are 8.3 s apart and found 2 of 10 spliced 10 s stretches.
- **Skipping all B-frames.** Decoding is about 1.6x faster (46x against 29x on 1280x800). Rejected: recall fell from 99.3% to 95.8%, and stayed at 97.8 to 98.3% after retuning.
- **Faster analysis code, or another language.** Rejected. Analysis is about 10% of the processing time (88 s against 866 s of decoding, in CPU time summed over 18 workers), so the most it could gain is 10%. Decoding already runs in FFmpeg's C code, and the image steps in OpenCV and NumPy.
- **GPU or hardware video decoding.** Not allowed. The brief asks for CPU.

All of these go in the write-up's speed against accuracy table.

## Write-up outline (2 pages at most)

1. The problem, and the one idea: ask whether the background moves.
2. What we tried first and why it failed.
3. The pipeline, and how it handles noise, clocks, light leaks and bystanders.
4. Results by category, with label caveats.
5. Speed, and the speed against accuracy table (FFmpeg, packet sizes, Tier 1, Tier 2, hand detector).
6. Failures and next steps.

## Checked against the brief

Read line by line on 2026-12-17.

| The brief asks for | Where it is covered | Status |
|---|---|---|
| Dead intervals of 10.0 s or more | Pipeline steps 9 and 10 | **Gap found and fixed.** A span cut off by the clip's start or end could give a shorter row |
| Still, black and frozen, including noise, clocks, bystanders and light leaks | Pipeline steps 4 to 10 | Covered. `frozen` is tested on synthetic video only |
| Steady-head, low-light and overexposed work must not be flagged | Measured per category | **Not fully met.** Steady-head 4.0%, low-light 13.5%, overexposed 0% of our test footage is flagged |
| Missed dead time matters most | 8 s minimum, 1 s extension, 10 s join, thresholds | 99.85% recall on our labels, 98.7% on blind labels |
| Classical methods tried, speed against accuracy shown | Write-up sections 2 and 5 | Covered |
| Significantly faster than realtime on CPU, "e.g., >= 10× realtime", with exact time and hardware | Build step 5 | Shipped tool: 625.8 s (29x) with one worker, 65.3 s (280x) with 18, on an Apple M5 Max (decision 37) |
| Different resolutions, frame rates and codecs | One fixed set of thresholds | Two camera types in the clips. Samples of four clips, re-encoded as H.265, VP9, 15 fps, 60 fps and 640x400, gave the same spans within 1.5 s. Active footage at 1 to 10 fps is not flagged |
| No per-clip hacks, code runs unmodified | One command, no per-clip settings | Covered |
| `predictions.csv` format | Command and output | Covered |
| README and one command for any folder | Command and output | Covered |
| Write-up of 1 to 2 pages with three topics | Write-up outline | Covered |
| Recall, FNR, precision, F1 and active FPR, strict and ±3.0 s, by category | `tools/evaluate.py` | **Was not spelled out. Added** |

## Risks

| Risk | Likely effect | Response |
|---|---|---|
| Very dark work in the hidden set | False positives. Dim footage is already at 13.5%. Darkening every clip to half brightness gives 13.9% FPR overall | Report it openly. Bag texture 0.6 is the lever. Do not raise the minimum length, because that drops real 10 s spans |
| A put-down camera on a surface that shakes | Missed dead time. Recall is 52% at 2 px of shake in a 1280 px wide picture | Known limit |
| People or objects moving over half the view or more | Missed dead time | Known limit of using the median cell |
| A camera nudged every 6 s or less | Missed dead time | Known limit, and unlikely |
| Work of 10 s or less between two dead spans | Lost | Accepted. The brief ranks missed dead time as worse |
| Black borders around the picture | Version 1 flagged active footage when borders covered half the frame | No clip has borders. Not handled |
| A new camera | FPR over 2%. Tuned on camera B and scored on camera A, it was 2.6 to 3.2% | One fixed threshold set, no per-clip tuning |
| Foggy or low-contrast work | False positives. At 30% contrast FPR rises from 1.2 to 3.6%, at 12% to 11.8%, in simulated footage (29 clips, without three blown-out ones) | Known limit |
| Grainy active footage | The noise rule flags more of it: 1.05% against 0.45% without it, at heavy simulated grain | Accepted. Without the rule, a grainy covered lens is found only 25% of the time, against 100% |
| Very bright dead scenes on standard-range video | Missed dead time | Seen only in simulated footage. Known limit |
| A picture that is fully white and does not change for 10 s or more | Flagged as `frozen` | Intended (decision 36). Work under light so strong that every pixel clips would be flagged too. Real overexposed work is not constant: 0 of 1153 s of it is flagged |
| Still camera at 1 fps, in 10-bit video or at tiny sizes | Found, but may be labelled `frozen` | Label only |
| Active footage from a fixed mount | Flagged as dead | Stated as a known limit. A hand detector is the next step |
| Moving bags unlike the two we have | Missed dead time | Few examples to learn from. Stated in the write-up |
| Label mistakes | Scores shift | Karl's review, then report scores on both the original and the reviewed labels |
| A slower evaluation machine | Lower speed | Report per-core speed and hardware |

Also expect a harmless macOS warning about duplicate libraries, because PyAV and OpenCV each ship their own FFmpeg. OpenCV is never used to open video.

## Settled

| Question | Answer |
|---|---|
| O01. Thresholds | The table above |
| O02. Trigger rates | In version 1, 8.4% of samples are ambiguous and 14% of sample times are tracked. Tier 3 is not used |
| O03. Clock position | Bottom right on camera B. No mask needed |
| O05. Climbing | Cut. The brief does not ask for it (decision 32) |
| O06. Decision log | `DECISIONS.md` in the repo, linked from the write-up |
| Bags, idle wearers, handled cameras, FPR limit | Karl's answers, decisions 3 to 6 |

## Still open

1. **False positives on steady-head and dim work.** Clips 006, 007, 012 and 030 hold 146 of the 171 wrongly flagged seconds. Karl's review confirmed they have no dead time. The total stays within the 2% limit, but the brief names these cases, so the write-up reports them.
2. **Evaluation hardware (O04).** Unknown. Speeds are reported for this Mac only.
3. **Is a learned approach expected?** Unknown. The plan compares against one in the write-up but ships none.

None of these blocks the build.
