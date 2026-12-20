# video-dead-time-detector

`deadtime` finds dead time in first-person video, on CPU. Dead time is a stretch of 10 s or more in which the camera is put down, covered, or frozen. Point the tool at a folder of video files, and it writes a CSV file with one row for each dead stretch.

The tool asks whether the background moves, not whether anything moves. A worn camera sways all the time, even when the wearer holds their head steady. A camera on a table keeps its background locked in place, even when people walk past, the light flickers, or a burned-in clock ticks. The tool compares each picture with the pictures 5 s before and 5 s after, cell by cell on a 6 by 8 grid, and keeps the change of the median cell. A hand or a bystander covers less than half of the cells, so the median ignores it. Separate rules catch a camera in a dark bag that moves, a grainy covered lens, and a frozen picture.

## Install

You need Python 3.12 or later. From the repository root, install into a new virtual environment:

```sh
python3.12 -m venv .venv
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
| `still_dead` | Camera put down or left somewhere. The background is locked in place, even if people move in front of it. |
| `black` | Lens covered, face-down in the dark, or inside a bag or pocket, including bags with light leaks. |
| `frozen` | The video repeats the same picture. |

A dead stretch starts when the footage becomes still, black, or frozen, and ends when that stops. Where the label changes inside a stretch, the tool splits the row, if both parts last at least 10 s. On the 32 development clips, 97.46% of the dead seconds that the tool finds get the right label. The errors are covered lenses near a light, which come out as `still_dead`.

## Score against the labels

```sh
python tools/evaluate.py predictions.csv labels.csv
```

`labels.csv` holds the reference labels for the 32 development clips. An AI agent labelled every clip from its frames before any detector ran. A person then reviewed all 32 clips in a timeline editor.

- Rows cover each clip from 0 s to its end. Each row is `active`, `still_dead`, `black`, `obstructed`, or `leave_out`.
- An `active` row can have a category: `steady` for steady-head work, `dim` for low-light work, `bright` for overexposed work, or `idle_worn` for a worn camera with an idle wearer.
- The scorer skips `leave_out` seconds. It leaves `obstructed` seconds out of the main score and counts them as dead in a second score.

The scorer works second by second and needs no video files. It prints recall, FNR, precision, F1, and active FPR, both strict and with ±3.0 s tolerance. The tolerant score skips the seconds within 3 s of each change in the labels. The scorer also prints recall for each label and FPR for each category.

## Results on the 32 development clips

Recall is the share of dead seconds flagged, FNR is the share missed, and active FPR is the share of active seconds flagged. The thresholds were fitted on these same 32 clips, so expect lower scores on new footage. Before any new footage was run, our estimate for it was 99.3 to 99.6% recall at 1.8 to 2.1% active FPR. That estimate comes from scoring each clip with thresholds tuned on the other 31. See "What to expect on new footage" in [`IMPLEMENTATION-PLAN.md`](IMPLEMENTATION-PLAN.md). The measured result is in [Result on unseen footage](#result-on-unseen-footage).

| Per second | Strict | ±3.0 s tolerance |
|---|---|---|
| Recall | 99.85% (5942 of 5951 s) | 99.95% (5843 of 5846 s) |
| FNR | 0.15% (9 s missed) | 0.05% (3 s missed) |
| Precision | 97.20% | 97.55% |
| F1 | 98.51% | 98.73% |
| Active FPR | 1.41% (171 of 12159 s) | 1.22% (147 of 12082 s) |

| Breakdown, strict | Score |
|---|---|
| `still_dead` recall | 99.81% (2100 of 2104 s) |
| `black` recall | 99.87% (3842 of 3847 s) |
| Steady-head work, FPR | 4.04% (49 of 1212 s) |
| Low-light work, FPR | 13.54% (88 of 650 s) |
| Overexposed work, FPR | 0.00% (0 of 1153 s) |
| Idle wearer, FPR | 0.00% (0 of 52 s) |

- **Dim and steady-head work are flagged most.** The tool flags 13.54% of low-light work and 4.04% of steady-head work, although both must be kept. Clips 006, 007, 012, and 030 hold 146 of the 171 wrongly flagged seconds.
- **The 2% FPR limit may not hold on new footage.** Tuned on 16 clips and scored on the other 16, FPR went over 2% in 42% of the splits.
- **The table has no `frozen` row.** No clip has frozen footage.
- **Obstructed footage is not in the main score.** The labels mark 114 s of it in clips 004 and 023, and the tool does not look for it. Counted as dead, strict recall is 98.02%.

## Result on unseen footage

After the design was frozen, we ran the tool, unchanged, on 106 clips that were never used for tuning. They hold 98.3 h of video, from 1.5 to 118 minutes per clip:

- 76 household clips at 1920x1080 and 29.97 fps, 72.9 h in all
- 30 automotive-workshop clips at 1280x800 and 30 fps, 25.4 h in all

Every clip ran without a failure. With 18 workers on the machine described under "Speed", the run took about 1,200 s, about 295 times realtime. That run also wrote review images, so it is not a clean timing.

<!-- UNSEEN-FIGURES -->

**These figures are preliminary.** AI agents reviewed the run from still frames, and the author's review of every clip in video is in progress. That review will replace these figures. The agents looked at still frames from every flagged interval (118), from every stretch the tool nearly flagged (160), and from 585 random unflagged windows of 20 s (3.25 h).

<!-- UNSEEN-FIGURES -->

| Measure | Result |
|---|---|
| Flagged | 22,000 s (6.2% of the footage) in 118 intervals. 56 clips have no flag |
| Flagged, by label | `black` 4.8 h, `still_dead` 1.3 h, `frozen` none |
| Flagged seconds judged dead | 20,298 s. Another 1,417 s are not dead, and 284 s are partly dead or unclear |
| Missed dead time found | 203 s confirmed, up to 325 s with the unclear cases. None of the random windows is fully dead |
| Recall | About 99.0%, or 98.4% with the unclear cases |
| Precision | 92.3% |
| Active FPR | About 0.43%, or 0.51% if the partly dead intervals count fully against the tool |

<!-- UNSEEN-FIGURES -->

- **Recall is an upper estimate.** About 89 h of unflagged footage was not reviewed, so dead time missed there is not counted.
- **`frozen` is still tested on synthetic video only.** The tool gave no `frozen` label on these clips.

<!-- UNSEEN-FIGURES -->

Where it failed:

- 1,290 of the 1,417 wrongly flagged seconds are dim but visible work labelled `black`: under a lifted car, in dim elevators, phone use in a dim room, and dim cleaning.
- 127 s are a wearer standing still, labelled `still_dead`.
- Most missed time is gaps inside one unchanged dead scene, such as a camera in a bag with a light fading in and out, and intervals that start or end 5 to 25 s short.
- Seven intervals that are rightly flagged have the wrong label.

<!-- UNSEEN-FIGURES -->

## Speed

Measured on an Apple M5 Max (18 cores, 64 GB of memory, macOS 26.7.3, Python 3.12.15), with `python -m deadtime` on the 32 development clips, about 5 hours of video:

- With 18 workers, one for each core, the run takes 65.3 s of wall-clock time (median of 5 runs, range 60.5 to 67.5 s). That is 280 times realtime.
- With one worker, the run takes 625.8 s (median of 3 runs, range 607.1 to 661.0 s). That is 29 times realtime.

Every run wrote the same `predictions.csv`. Another job used the machine on and off during these runs, so they are not a best case.

The goal is at least 10 times realtime on CPU. Each run prints its own speed, so you can check it on your machine. [`WRITEUP.md`](WRITEUP.md) explains what makes the tool fast and compares it with the other methods we tried.

## Known limits

The Risks table in [`IMPLEMENTATION-PLAN.md`](IMPLEMENTATION-PLAN.md) gives the evidence for each limit found on the development clips. The two limits found on the unseen clips link to their evidence.

- **Dim and steady-head work.** The tool flags 13.54% of low-light work and 4.04% of steady-head work. Darkening every clip to half brightness gives 13.9% FPR overall.
- **Dim but visible work flagged as `black`.** On the unseen clips, the tool flagged dim but visible work as `black`: under a lifted car, in dim elevators, phone use in a dim room, and dim cleaning. See [Result on unseen footage](#result-on-unseen-footage).
  <!-- UNSEEN-FIGURES -->
- **Gaps inside one dead scene, and short ends.** On the unseen clips, the tool left gaps inside one unchanged dead scene, such as a camera in a bag with a light fading in and out. Some intervals also start or end 5 to 25 s short. See [Result on unseen footage](#result-on-unseen-footage).
  <!-- UNSEEN-FIGURES -->
- **Active footage from a fixed mount.** A worn camera that does not move at all is flagged as dead.
- **Obstructed footage.** Footage of 10 s or more with nothing usable in view, that is not still, black, or frozen, is in the labels but not detected.
- **`frozen` is tested on synthetic video only.** No development clip has a frozen stretch.
- **A new camera.** The clips come from two cameras. Camera A records at 1280x800. Camera B has a burned-in clock and records at 1920x1080, 1280x720, and 848x480. Tuned on camera B's clips and scored on camera A's, FPR was 2.6 to 3.2%.
- **A put-down camera on a surface that shakes.** Recall is 52% at 2 px of shake in a 1280 px wide picture.
- **Movement over half the view.** When people or objects move over half the view or more in front of a put-down camera, the tool misses the dead time.
- **Work of 10 s or less between two dead spans.** The tool joins the two spans, so that work is lost.
- **Low-contrast work.** In simulated footage (29 clips, without three blown-out ones), FPR rises from 1.2% to 3.6% at 30% contrast, and to 11.8% at 12%.
- **Grainy active footage.** At heavy simulated grain, FPR is 1.05% with the noise rule and 0.45% without it. Without the rule, a grainy covered lens is found 25% of the time, against 100% with it.
- **Very bright dead scenes in standard-range video.** Simulated tests show that the tool can miss them.
- **A constant white picture is treated as frozen.** A picture that is fully white and does not change for about 10 s is flagged as `frozen`, by design. If every pixel clipped to white while work went on, the tool could not tell. Real overexposed work is not constant, and none of it is flagged in the clips.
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
  __main__.py      command line, workers, and CSV output
  decode.py        video file to samples: two per second, brightness only, 320 px wide
  signals.py       samples to background change, texture, brightness, and point tracking
  rules.py         signals to labelled segments, and every threshold
  types.py         the data shapes passed between the modules
tools/evaluate.py  scores predictions.csv against labels.csv
tests/
labels.csv         reference labels for the 32 development clips
predictions.csv    the tool's output on the 32 development clips
```

These documents explain the work:

- [`WRITEUP.md`](WRITEUP.md) is the two-page technical write-up: method, how we checked it, speed, the two versions, and failure modes. [`WRITEUP.pdf`](WRITEUP.pdf) is the same text as a PDF.
- [`IMPLEMENTATION-PLAN.md`](IMPLEMENTATION-PLAN.md) is the frozen design, with every threshold and the risks.
- [`DECISIONS.md`](DECISIONS.md) records each design decision, with its evidence and what was rejected.
- [`VALIDATION-REPORT.md`](VALIDATION-REPORT.md) holds the measurements behind the design and the red-team results.
- [`BENCHMARK-HUNT.md`](BENCHMARK-HUNT.md) records the search for an outside benchmark. None fits this task.

## Privacy

The development clips show identifiable people, so the clips and frames from them are not in this repository. `.gitignore` blocks video and image files.

## License

MIT. See [`LICENSE`](LICENSE).
