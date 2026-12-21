# video-dead-time-detector

`deadtime` finds dead time in first-person video, on CPU. Dead time is a stretch of 10 s or more in which the camera is put down, covered, or frozen. Point the tool at a folder of video files, and it writes a CSV file with one row for each dead stretch.

The tool asks whether the background moves, not whether anything moves. A worn camera sways all the time, even when the wearer holds their head steady. A camera on a table keeps its background locked in place, even when people walk past, the light flickers, or a burned-in clock ticks. The tool compares each picture with the pictures 5 s before and 5 s after, cell by cell on a 6 by 8 grid, and keeps the change of the median cell. A hand or a bystander covers less than half of the cells, so the median ignores it. Separate rules catch a camera in a dark bag that moves, a grainy covered lens, and a frozen picture. Each dead stretch then grows over its calm edges, where the camera settles or the light flickers.

On 106 later clips (98.3 h), which arrived after the first version but helped choose the final version's two rules, the tool finds 99.33% of dead seconds and flags 0.44% of active seconds. On one CPU core it runs at 30 times realtime. [Results](#results) and [Speed](#speed) give the details, and [`WRITEUP.md`](WRITEUP.md) explains the method.

## Install

From the repository root, install into a new virtual environment, with `python3` being Python 3.12 or later:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install .
```

`pyproject.toml` pins the four dependencies: PyAV, OpenCV, NumPy, and SciPy. Their prebuilt packages need macOS 15 or later, Linux with glibc 2.28 or later (for example Ubuntu 20.04 or later), or Windows.

## Run

```sh
python -m deadtime /path/to/clips --out predictions.csv
```

- The tool reads every `.mp4`, `.mov`, `.m4v`, `.mkv`, `.avi`, and `.webm` file directly inside the folder. It does not look in subfolders.
- `--out` is required, and its folder must exist. Files whose names start with a dot are skipped.
- `--workers N` sets how many clips run at once, one process each. The default is the number of CPU cores, or the number of clips if that is smaller.
- At the end, the tool prints one line with the number of clips, the seconds of video, the wall-clock time, the speed as a multiple of realtime, and the number of workers.
- If a file cannot be read, the tool names it on stderr, still writes the rows for the other clips, and exits with code 1. A file with damaged packets still runs and gets one warning on stderr.

On macOS, a run can print lines such as `objc[...]: Class AVFFrameReceiver is implemented in both .../av/.dylibs/libavdevice... and .../cv2/.dylibs/libavdevice...`. PyAV and OpenCV each ship their own copy of the FFmpeg libraries. The tool opens video through PyAV only, so the warning is harmless.

## Output

`predictions.csv` has one row for each dead stretch, sorted by clip and then by start time:

```csv
clip,start_s,end_s,label
clip_004.mp4,133.0,246.0,black
clip_031.mp4,139.0,402.5,still_dead
```

- `start_s` and `end_s` are seconds from the start of the clip, with one decimal place.
- Every row lasts at least 10.0 s, and 0 ≤ `start_s` < `end_s` ≤ the clip's duration.
- A clip with no dead time has no rows.

| Label | Meaning |
|---|---|
| `still_dead` | Camera put down or left somewhere, with the scene in view. The background is locked in place, even if people move in front of it. |
| `black` | Lens covered, face-down in the dark, or inside a bag or pocket, including bags with light leaks. The picture is dim and shows no detail. |
| `frozen` | The video repeats the same picture. |

A dead stretch covers the footage that is still, black, or frozen, and the calm edges around it. Where the label changes inside a stretch, the tool splits the row, if both parts last at least 10 s. Of the dead seconds the tool finds, 98.67% get the right label on the 32 development clips and 96.64% on the 106 unseen clips. Most errors on the unseen clips are dark put-down scenes named `black` (673 of 687 wrong seconds). On the development clips, 78 of the 79 wrong seconds are one `black` stretch in clip 002 named `still_dead`.

## Results

Recall is the share of dead seconds flagged, FNR is the share missed, and active FPR is the share of active seconds flagged. All figures are for the final version, per second. "Development" is the 32 clips the tool was built on (5.07 h). "Unseen" is 106 clips (98.3 h) of household and automotive-workshop footage that arrived after the first version was finished. They are unseen by the first version only. Two rules of the final version were chosen with them in view, so they are not a clean test of it.

| Per second | Development, strict | Development, ±3.0 s | Unseen, strict | Unseen, ±3.0 s |
|---|---|---|---|---|
| Recall | 99.87% (5943 of 5951 s) | 99.95% (5843 of 5846 s) | 99.33% (20470 of 20609 s) | 99.44% (20341 of 20456 s) |
| FNR | 0.13% (8 s missed) | 0.05% (3 s missed) | 0.67% (139 s missed) | 0.56% (115 s missed) |
| Precision | 96.24% | 96.56% | 93.36% | 93.39% |
| F1 | 98.02% | 98.23% | 96.25% | 96.32% |
| Active FPR | 1.91% (232 of 12159 s) | 1.72% (208 of 12082 s) | 0.44% (1455 of 332096 s) | 0.43% (1440 of 331884 s) |

| Breakdown, strict | Development | Unseen |
|---|---|---|
| `still_dead` recall | 99.81% (2100 of 2104 s) | 98.75% (7450 of 7544 s) |
| `black` recall | 99.90% (3843 of 3847 s) | 99.66% (13020 of 13065 s) |
| Steady-head work, FPR | 9.08% (110 of 1212 s) | Not labelled |
| Low-light work, FPR | 13.54% (88 of 650 s) | Not labelled |
| Overexposed work, FPR | 0.00% (0 of 1153 s) | Not labelled |
| Idle wearer, FPR | 0.00% (0 of 52 s) | Not labelled |
| Obstructed counted as dead, recall | 98.04% (5946 of 6065 s) | 97.18% (20563 of 21160 s) |

- **The first version scored 99.85% recall at 1.41% FPR on the development clips, and 98.34% at 0.44% on the unseen clips.** The final version adds two rules, decisions 38 and 39 in [`DECISIONS.md`](DECISIONS.md). [`WRITEUP.md`](WRITEUP.md) compares the two versions.
- **Steady-head work is the main cost of the final version.** All 61 extra wrongly flagged seconds on the development clips are steady-head work in clip 012.
- **The table has no `frozen` row.** The tool gave no `frozen` label on either set.
- **Obstructed footage is not in the main score.** The tool does not look for it. The last row counts it as dead.

## How these numbers were measured

`tools/evaluate.py` scores a predictions file against a labels file, second by second, and needs no video files. These two commands print every figure in the tables above:

```sh
python tools/evaluate.py predictions.csv labels.csv
python tools/evaluate.py predictions-unseen.csv labels-unseen.csv
```

- **Development labels.** An AI agent labelled every development clip from its frames before any detector ran. I then reviewed all 32 clips in a timeline editor. `labels.csv` holds the result.
- **Unseen labels.** The 106 unseen clips were labelled in six steps:
  1. The first version ran on all 106 clips and flagged 118 intervals.
  2. I went through every clip in a timeline editor. I kept, corrected or deleted each of the 118 intervals, and added the dead time it missed. I deleted 59 outright.
  3. Independent AI reviewers re-checked 110 intervals from frames with 30 s of context: the 51 in my labels, kept, corrected or added, and the 59 I deleted outright.
  4. All 98.3 h were swept at one frame per 3 s (1,174 contact sheets) for dead time that nobody had marked.
  5. The 17 strongest candidates were settled at one frame per second by measuring how far the picture moved. A put-down camera moved under 0.5 px in 5 s, and a worn one 1 to 60 px. 11 candidates were a worn camera held still. None added dead time outside the existing labels.
  6. Steps 3 to 5 changed 14 of my labels: 8 boundary moves of 3 to 20 s (56 s in all) and 6 type fixes.
- **A possible lean.** The unseen labels started from the first version's output, so they could lean toward it. The sweep in step 4 checks for missed stretches, and the independent re-check of every interval in step 3 checks boundaries and types.
- **Scoring.** Each second is dead or active. `obstructed` and `leave_out` seconds are left out of the main score. In `labels-unseen.csv`, `leave_out` marks the 653 s that I gave a note instead of a label. Counted as active, they would raise the unseen FPR from 0.44% to 0.49%. The ±3.0 s score also skips the seconds within 3 s of each change in the labels.
- **Label files.** Rows cover each clip from 0 s to its end. Each row is `active`, `still_dead`, `black`, `frozen`, `obstructed`, or `leave_out`. An `active` row in `labels.csv` can have a category: `steady` for steady-head work, `dim` for low-light work, `bright` for overexposed work, or `idle_worn` for a worn camera with an idle wearer. `labels-unseen.csv` has no categories.
- **Choosing the final rules.** The two changes in the final version were chosen with the unseen clips in view, so those clips are no longer a clean test of it. The 203 dead seconds that the final version gains there come from 7 clips, 130 s of them from one. The `black` naming thresholds have no held-out check. See decisions 38 to 40.

## Speed

Measured on an Apple M5 Max (18 cores, 64 GB of memory, macOS 26.7.3, Python 3.12.15), with `python -m deadtime` on the 32 development clips, 18,255 s of video:

- With 18 workers, one for each core, the run takes 61.5 s of wall-clock time (median of 3 runs, range 59.0 to 62.5 s). That is 297 times realtime.
- With one worker, the run takes 603.4 s (one run). That is 30 times realtime.
- On the 106 unseen clips, 353,959 s of video, the run takes 1,361.4 s with 18 workers (one run). That is 260 times realtime.

Every run wrote a file identical to `predictions.csv` or `predictions-unseen.csv` in this repository. The brief's target is at least 10 times realtime on CPU. Each run prints its own speed, so you can check it on your machine. [`WRITEUP.md`](WRITEUP.md) explains what makes the tool fast and compares it with the other methods I tried.

## Known limits

The Risks table in [`IMPLEMENTATION-PLAN.md`](IMPLEMENTATION-PLAN.md) gives the evidence for each limit found on the development clips with the first version. Rates on the development clips come from the clips the thresholds were tuned on, so expect higher rates on new footage.

- **Dim work flagged as `black`.** On the unseen clips, 70 of the 107 rows hold no dead time, and 57 of those are named `black`. 59 of the 70 are intervals I deleted outright, and the reviewers who re-checked them described each one as phone use in dim light, work under a car or dashboard, dim work with hands or arms visible, or a worn camera pointed at the floor. The other 11 lie on stretches I marked obstructed or gave a note. On the development clips, the tool flags 13.54% of low-light work. With thresholds tuned without the clip being scored, the first version flagged 15.8 to 21.5%.
- **Steady-head work.** The tool flags 9.08% of steady-head work on the development clips, all of it in clip 012. With thresholds tuned without the clip being scored, the first version flagged 5.9 to 6.8%.
- **The FPR may not stay low on new footage.** Tuned on 16 development clips and scored on the other 16, the first version's FPR went over 2% in 42% of the splits.
- **A worn camera that does not move.** A wearer who stands perfectly still, or a camera on a fixed mount, can look the same as a camera put down.
- **Dark scenes are named `black`.** A put-down camera in a scene too dark to show detail is named `black`, even when a person can make out the scene. The flagged seconds are the same either way.
- **Obstructed footage.** Footage of 10 s or more with nothing usable in view, that is not still, black, or frozen, is in the labels but not detected.
- **`frozen` is tested on synthetic video only.** The tool gave no `frozen` label on either set.
- **A new camera.** The development clips come from two cameras. Camera A records at 1280x800. Camera B has a burned-in clock and records at 1920x1080, 1280x720, and 848x480. Tuned on camera B's clips and scored on camera A's, FPR was 2.6 to 3.2%.
- **A put-down camera on a surface that shakes.** Recall is 52% at 2 px of shake in a 1280 px wide picture.
- **Movement over half the view.** When people or objects move over half the view or more in front of a put-down camera, the tool misses the dead time.
- **Work of 10 s or less between two dead spans.** The tool joins the two spans, so that work is lost.
- **Low-contrast work.** In simulated footage (29 clips, without three blown-out ones), FPR rises from 1.2% to 3.6% at 30% contrast, and to 11.8% at 12%.
- **Grainy active footage.** At heavy simulated grain, FPR is 1.05% with the noise rule and 0.45% without it. Without the rule, a grainy covered lens is found 25% of the time, against 100% with it.
- **Very bright dead scenes in standard-range video.** Simulated tests show that the tool can miss them.
- **A constant white picture is treated as frozen.** A picture that is fully white and does not change for about 10 s is flagged as `frozen`, by design. If every pixel clipped to white while work went on, the tool could not tell. Real overexposed work is not constant, and none of it is flagged in the development clips.
- **Memory on long clips.** A worker holds every sample of its clip in memory, and needs about 1.3 GB per hour of landscape video and about 4 GB per hour of portrait video. For clips of an hour or more, use fewer workers.
- **Damage the reader hides.** A damaged file normally prints one warning. When a Matroska or transport-stream reader skips damaged data without reporting it, nothing is printed.
- **Black borders around the picture** are not handled. No clip has them.

## Tests

```sh
pip install ".[dev]"
pytest
```

The tests build small synthetic videos as they run, so they need no clips.

## Repository layout

```
deadtime/
  __main__.py            command line, workers, and CSV output
  decode.py              video file to samples: two per second, brightness only, 320 px wide
  signals.py             samples to background change, texture, brightness, and point tracking
  rules.py               signals to labelled segments, and every threshold
  types.py               the data shapes passed between the modules
tools/evaluate.py        scores a predictions file against a labels file
tests/
labels.csv               reference labels for the 32 development clips
predictions.csv          the tool's output on the 32 development clips
labels-unseen.csv        reference labels for the 106 unseen clips
predictions-unseen.csv   the tool's output on the 106 unseen clips
```

These documents explain the work:

- [`WRITEUP.md`](WRITEUP.md) is the two-page technical write-up: method, how I checked it, speed, the two versions, and failure modes. [`WRITEUP.pdf`](WRITEUP.pdf) is the same text as a PDF.
- [`DECISIONS.md`](DECISIONS.md) records each design decision, with its evidence and what was rejected.
- [`IMPLEMENTATION-PLAN.md`](IMPLEMENTATION-PLAN.md) is the design approved for the first build, with every threshold and the risks.
- [`VALIDATION-REPORT.md`](VALIDATION-REPORT.md) holds the measurements behind the first design and the red-team results.
- [`BENCHMARK-HUNT.md`](BENCHMARK-HUNT.md) records the search for an outside benchmark. None fits this task.

## Privacy

The clips show identifiable people, so the clips and frames from them are not in this repository. `.gitignore` blocks video and image files. The label files hold only timestamps and labels.

## License

MIT. See [`LICENSE`](LICENSE).

The MIT license covers the code in this repository, and the prebuilt PyAV packages that the tool depends on include the GPL libraries x264 and x265.
