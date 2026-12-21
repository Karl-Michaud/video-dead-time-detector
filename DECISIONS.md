# Decisions

How this detector was designed: what we decided, why, what we rejected, and what would change our mind.
Entries are added when the decision is made. Wrong turns stay in, marked as overturned.

**Status:** Decided, Proposed (until Karl approves), Provisional (needs data), or Overturned.

## Log

### 1. Measure before building
- **2026-12-16. Decided.**
- **Decision:** No detector code until the methods are tested on the real clips and the plan is approved.
- **Why:** The code runs unmodified on a hidden set. A threshold nobody measured would fail there unseen.
- **Rejected:** Build first and tune later. That hides threshold choices inside code.

### 2. Label every clip by eye before running any detector
- **2026-12-16. Decided.**
- **Decision:** One person-equivalent pass over all 32 clips: one frame per 8.3 s, then 1 s strips at each boundary. Labels were written down before any score was computed. An AI agent (Claude) made the labels; a human reviews the borderline ones.
- **Why:** No public dataset labels this task (see `BENCHMARK-HUNT.md`). Labels made after seeing detector output would flatter the detector.
- **Rejected:** Borrowing an ego dataset as ground truth. None marks put-down, covered or frozen spans.
- **Would change it:** A labelled set from the evaluators.

### 3. A camera carried in a bag is dead, even when it moves and light leaks in
- **2026-12-16. Decided by Karl.**
- **Decision:** Label it `black`.
- **Why:** The brief says bags with light leaks are unusable. Clips 004 and 026 show leaks that move and cover much of the frame.
- **Effect:** "Dead" is not the same as "still". A stillness test alone cannot pass.
- **Would change it:** Evaluators' labels that treat it differently.

### 4. A worn camera with an idle wearer is kept
- **2026-12-16. Decided by Karl.**
- **Why:** The brief defines `still_dead` as put down or unattended.
- **Rejected:** Flagging idle time. It looks almost the same as steady-head work, which must be kept.
- **Would change it:** Evaluators' labels that treat it differently.

### 5. Handled-camera footage is ambiguous and is not scored
- **2026-12-16. Decided by Karl.**
- **Decision:** Footage such as the opening of clip 023, shot against someone's face, is reported separately and left out of tuning.
- **Why:** The brief does not settle it, and forcing a label would tune thresholds to a guess.
- **Would change it:** Evaluators' labels that treat it differently.

### 6. False positive limit: 2% of active seconds
- **2026-12-16. Decided by Karl.**
- **Decision:** Maximise dead-time recall, subject to flagging at most 2% of active seconds.
- **Why:** The brief ranks missed dead time as worse than lost footage, but asks for false positives to stay controlled.
- **Would change it:** Evaluators stating a different balance.

### 7. Overturned: "local motion means a hand is working"
- **2026-12-16. Overturned by measurement.** This was the core of the original plan.
- **Original idea:** With a steady head, most grid cells sit at the noise floor and a few cells over the hands do not. So persistent local motion vetoes "dead".
- **What we measured:** The veto fired during 55 to 97% of dead time in clips 18, 22, 23, 26 and 31. Seated bystanders and flickering light leaks are persistent too. Recall was 62% on all clips. Retuning it on the dev clips reached 65%.
- **What also failed:** A steady head does not leave the background still. Over 5 s the median cell typically changes by 3 to 34 grey levels in steady work, against 0.2 to 2.0 in footage that is still, black or covered. The moving bag in clip 026 sits at 9.8 and needs its own rule (decision 11).

### 8. Ask whether the background moves, not whether something moves
- **2026-12-16. Decided.**
- **Decision:** Compare each frame with those 5 s before and after. Remove the overall brightness shift, take the median grid cell, and call the camera still when that median stays low.
- **Why:** A worn camera always sways. A bystander or a hand covers less than half the cells, so the median ignores both.
- **Evidence:** This test plus the bag rule, without Tier 2: 98.9% recall at 1.6% false positives on the held-out clips, 97.7% at 1.5% on all 32.
- **Looking both ways matters:** looking back only costs 2.3 points of held-out recall, because the moment of putting the camera down contaminates the next 5 s.
- **Known limit:** If the camera is worn but truly motionless (a locked mount), this flags it. Synthetic test s08 shows it.
- **Would change it:** Active footage from fixed mounts in the hidden set.

### 9. Overturned: thresholds as multiples of a per-clip noise floor
- **2026-12-16. Overturned by measurement.**
- **What we measured:** Dividing by the per-clip floor cut recall at 1% false positives from 97.6% to 55.8%.
- **Why it fails:** Many clips have no still moment, so the "floor" measures motion instead. After downscaling and blurring, real sensor noise is small on every camera here, well below the sway of a head.
- **Now:** One fixed threshold for all clips. It transfers between the two main camera groups (decision 13).

### 10. Ignore blown-out cells
- **2026-12-16. Decided.**
- **Why:** A white, clipped cell cannot show motion, so sunlit work looked still. With those cells included, false positives rose from 1.8% to 7.6%.
- **Detail:** White is 255 in full-range files and lower in the others (camera B's brightest pixels sit at 204 to 227), so the cutoff must follow the file's colour range. A synthetic test caught this.

### 11. Overturned: black means median luma under 12
- **2026-12-16. Overturned by measurement.**
- **What we measured:** In black spans the typical median luma runs from 5 to 28, and a covered lens close to a light reaches 34 to 78. In the moving bag of clip 026 the typical 95th percentile is 67 to 103, depending on which frames are sampled, far past the planned limit of 24.
- **Now:** Darkness does not decide whether footage is dead. Stillness catches a covered lens, and a second rule catches moving bags: the median cell has almost no texture for a sustained period. Luma is used for that rule's upper bound and to choose the label.
- **Weak point:** Only two clips show a moving bag, and the darkest real work looks similar. This rule causes part of the remaining false positives.

### 12. Overturned: frozen means identical frames
- **2026-12-16. Overturned by measurement.**
- **What we measured:** In synthetic freezes encoded as H.264, 0 to 9% of sampled frames were bit-identical. The change over 0.5 s was about 0.001 grey levels, against 0.072 in the quietest real still footage.
- **Now:** Frozen means an almost zero change, sustained.
- **Honest limit:** We found no frozen segment in the 32 clips, so this class rests on synthetic tests.

### 13. Keep Tier 2, but change what it measures
- **2026-12-16. Decided.**
- **Decision:** In ambiguous samples only, track up to 200 points over 5 s and ask what share moved less than half a pixel.
- **Evidence:** On the hard samples, recall at 1% false positives rose from 23% to 64%. It costs about 1.5 ms per check.
- **Rejected:** Homography size, the original Tier 2 signal. It did not give a usable threshold.
- **Transfer:** Tuned on one camera group and tested on the other, recall stayed at 98.9% and 99.2%. False positives were 0.1% one way and 3.4% the other, so the limit in decision 6 is not guaranteed on a new camera.

### 14. No hand detector in the core
- **2026-12-16. Decided.**
- **What we measured:** MediaPipe Hands takes 10.2 ms per frame. It found a hand in 28% of active seconds, 0.2% of put-down seconds and no black or covered seconds. As a rescue step it cut version 1's false positives from 171 s to 145 s and left recall unchanged.
- **Why not:** A small gain for a new dependency and a model file. Speed is not the reason.
- **Would change it:** A hidden set with much more steady-head work.

### 15. Skip only the frames no other frame needs
- **2026-12-16. Decided.**
- **Why:** Decoding is nearly all of the cost. Skipping these frames makes decoding 1.4 to 1.7 times faster, and the scores match decoding everything (99.3% against 99.1% recall, FPR about 1.2% for both).
- **Rejected, skipping all B-frames:** Faster again, but recall falls to 95.8%, or 97.8 to 98.3% after retuning.
- **Rejected, keyframes as a first pass:** Keyframes are 8.3 s apart, so it found only 2 of 10 spliced stretches lasting 10 s. Adding a mid-point frame fixed that, but the simpler version already beats the 10x target.
- **Would change it:** A much slower evaluation machine.

### 16. Final thresholds, and how much to trust them
- **2026-12-16. Provisional until the borderline labels were reviewed, which decision 22 records.**
- **Decision:** One fixed set for every clip, fitted on all 32 clips and listed in `IMPLEMENTATION-PLAN.md`.
- **Aim for 1.2% FPR when tuning, not 2%:** Aiming for exactly 2% gives 2.3% when each clip is left out in turn. Aiming for 1.2% gives 1.7%. With the extension of decision 20 the aim became 1.5%, which picks the same thresholds.
- **Result:** 99.3% recall at 1.2% FPR on all clips. Tuned on the dev clips alone, the held-out clips score 99.1% at 1.7%.
- **Not a blind test:** Held-out scores were seen along the way, and all 32 clips informed the choice of signals.
- **Uncertainty:** The 95% range for FPR on left-out clips is 0.4 to 3.4%, so the 2% limit may not hold on new footage.
- **The main trade-off:** The texture threshold of the bag rule. We chose 0.7. At 0.8, recall gains 0.1 points and FPR rises from 1.2% to 1.3%. At 1.05, FPR reaches 2.8%.
- **Transfer:** With these decode settings, tuning on camera B and testing on camera A gives 3.9% FPR. This replaces the 3.4% in decision 13.
- **Rejected:** The set that tuning picks at a 2% aim. It reaches 2.0% FPR on the held-out clips.
- **Would change it:** Karl's label review, or more footage of moving bags and dark work.

### 17. Keep observed spans of 8 s, not 9 s
- **2026-12-16. Decided.**
- **Why:** The target is 10 s, but smoothing trims the ends. The shortest real dead span was 15.5 s in the original labels and is 12.5 s in the reviewed ones, so the clips cannot show this. We spliced 168 real spans of 10 to 15 s into active footage. An 8 s minimum found 166, and 9 s found 164.
- **Cost:** None on the 32 clips. A dead span of 8 to 10 s may also be flagged.
- **Would change it:** Evaluators penalising spans just under 10 s.

### 18. Build approach A
- **2026-12-16. Proposed. Approved by Karl on 2026-12-18 (decision 32).**
- **Decision:** The two-tier classical cascade with the new core signal.
- **Rejected, approach B (no Tier 2):** 97.7% recall against 99.3%. It remains the fallback.
- **Rejected, approach C (add a hand detector):** See decision 14.
- **Rejected, FFmpeg's own detectors:** 25.2% recall by default and 90.1% at 1.13% FPR once tuned. We first reported 77.7%, which was not a fair test. They stay as the baseline in the write-up.
- **Rejected, packet sizes alone:** 56% recall at 2% FPR.
- **Would change it:** The evaluators asking for a learned approach.

### 19. An independent check before approval
- **2026-12-16. Done.**
- **What happened:** A second AI agent rescored the detector with its own code and traced the numbers to their sources. The headline scores matched exactly.
- **What it corrected:** The held-out score was described too generously. The report also gave the grid too much credit: comparing over 5 s in both directions does most of the work, and the grid adds about 1 point. The plan was missing details needed to rebuild the detector. All three are fixed.

### 20. Lean further towards recall: extend each span by 1 s
- **2026-12-17. Proposed with the plan, after Karl pointed back to the brief's first priority: missed dead time is worse than false positives. Approved by Karl on 2026-12-18 (decision 32).**
- **Why:** Decision 16 gave up some recall to leave margin on false positives. All 41 missed seconds turned out to be short pieces, mostly at the start or end of a dead span. No span was missed outright.
- **Decision:** Extend every span by 1 s at both ends and keep the thresholds.
- **Result:** Recall on all clips rises from 99.3% to 99.6%, and FPR from 1.2% to 1.4%. On left-out clips FPR is about 1.9%, with a 95% range of 0.5 to 3.7%. This replaces the scores in decision 16.
- **Rejected, loosening thresholds:** Raising the bag texture threshold to 0.9 removes 9 missed seconds for 80 s of extra false positives. The extension removes 17 for 32.
- **Would change it:** A hidden set where the extra false positives matter more than the recall.

### 21. Keep the brief's three labels
- **Overturned the same day by decision 24.** Its claim that every dead span fits one of the three was wrong.
- **2026-12-17. Proposed with the plan, after Karl asked for every interval to say which kind of dead time it is.**
- **Decision:** Each interval is labelled `still_dead`, `black` or `frozen`. No custom labels.
- **Why:** The brief invites us to extend the list, but every dead span in the 32 clips fits one of the three. A custom label might not match the evaluators' own in their per-type scores.
- **Not recommended, a label for idle wearers:** Karl raised this over clip 031. The camera is still worn (decision 4), and we have no cheap way to tell idle from working. Flagging every stretch of 10 s or more without a detected hand would discard 44% of the footage we want to keep. It would also miss clip 031 from 0:22 to 0:52, where a hand is detected in 63% of the seconds.
- **Rejected, splitting `black` into bag and covered lens:** Both mean the same to the next stage, and we have not tested telling them apart.
- **Would change it:** A kind of unusable footage that fits none of the three.

### 22. Karl's label review
- **2026-12-17. Done.** Karl checked all 32 clips in a timeline editor that starts from Claude's labels, so the review is not blind.
- **Clip 031, 0:22 to 0:52:** Keep. The camera is worn, even though little happens.
- **Clip 018, 0:00 to 0:12.5:** Dead, `still_dead`. Claude first suggested leaving it out because the camera is picked up after about 9 s. Karl pointed out that the hand then covers the lens, so nothing is usable until about 12.5 s.
- **Clip 026, 0:00 to 9:00:** Dead, `black`. The camera is carried in a bag with gaps in it. The brief's note on `black` describes bags with bright light leaks.
- **Clip 031, 2:17.5 to 6:41.5:** Dead, `still_dead`, although people work in the background. The brief's note on `still_dead` covers bystanders.
- **Clip 031, 6:41.5 to the end:** Keep. Karl asked whether it is obstructed. The wearer picks the camera up and handles cables in strong sunlight, which matches the brief's keep rule for overexposed footage.
- **Effect on scores:** Recall stays at 99.6% and FPR at 1.4%. Missed seconds go from 24 to 26. With obstructed footage counted as dead, recall is 97.7%.

### 23. A bonus step to find useful footage, only after the main work
- **2026-12-17. Proposed with the plan. Karl's idea. Approved by Karl on 2026-12-18 (decision 32).**
- **Decision:** If time allows, add a separate command that ranks kept footage by signs of hands at work. It never changes `predictions.csv`. Since decision 26 it comes after detecting obstructed footage.
- **Why:** Clip 031 shows footage that passes Stage 0 but has little value. The brief allows learned models, but it does not ask for this step.
- **Rejected, deleting footage without hands:** See decision 21. It would discard 44% of the footage we want to keep.
- **Would change it:** No time left before December 22, or a ranking that does not separate useful from idle footage.

### 24. A fourth label, `obstructed`
- **Changed by decision 26.** It stays as a label, but the main tool does not detect it.
- **2026-12-17. Proposed, after Karl challenged whether the three labels cover footage that is visible but unusable.**
- **What we found:** Claude had treated the first 86.5 s of clip 023 as one ambiguous block. It is several different things. The wearer's own face blocks most of the lens from 0:00 to 0:22.5 and from 0:45 to 1:18. Between those, the camera is worn normally.
- **Decision:** Label footage as `obstructed` when something in front of the lens leaves nothing usable for 10 s or more. It counts as dead. The test is usability, not how much of the view is filled.
- **Rejected, a percentage rule such as "70% covered":** We flagged every stretch where one smooth surface fills as much of the view as in clip 023. It caught 34 other stretches, 7.5% of the footage we keep. We looked at all 34. Two are moments where a camera is taken off or put away, in clips 004 and 009. The rest are normal use, such as wiping a wall or working under a car.
- **Rejected, calling it `black`:** "Lens covered" could be read that way, but the picture is bright and the room is partly visible.
- **Why:** The brief's goal is finding unusable segments, and it invites new categories based on the footage. These stretches are not still, dark or frozen.
- **Not obstructed:** Hands, tools or car parts that block the view during work. A few seconds of blocked view before the lens goes fully dark belong to the `black` span, as at 2:11 in clip 004.
- **Effect:** The detector misses almost all of these 55 s.
- **Next:** During the build, test whether one general rule can catch it without losing active footage. That search found no second clip with it (clip 004 was added later, in decision 26), so a rule tuned to this one is not acceptable. Our first search could not have found it, because it missed clip 023 itself. If none works, report it as a known miss.
- **Risk:** The evaluators may count this footage as active.

### 25. How to mark mixed dead footage
- **Overturned the same day by decision 26** for the main tool. The joining rule moves to the follow-up.
- **2026-12-17. Decided by Karl.**
- **Decision:** A short obstructed stretch that touches another dead span is added to that span and takes its label. Obstructed footage of 10 s or more gets its own span. The full rule is in `IMPLEMENTATION-PLAN.md`.
- **Why:** Footage stays unusable while a camera is being covered or put away, so the dead span should include it. The total dead time is the same whichever label is used.
- **Applied to:** Clip 004, where `black` now starts at 2:11.1 and not 2:14.5. Clip 018, where a hand covers the lens for the last 3 s of a `still_dead` span.
- **Would change it:** Evaluators' labels that treat covering and uncovering as active.

### 26. The main tool finds three types. Obstructed footage is a follow-up
- **2026-12-17. Decided by Karl.**
- **Decision:** The main tool finds still, black and frozen footage only. A dead span starts and ends with those, so partly blocked seconds at its edges are not added. Clip 004 goes back to `black` from 2:14.5.
- **Why:** Karl spotted a contradiction in decision 25. It counted obstructed seconds as `black` while the tool was not meant to look for them.
- **Follow-up, only once the main tool is finished:** Detect obstructed stretches of 10 s or more. Join an obstructed stretch to a dead span it touches.
- **Also labelled `obstructed` by hand:** Clip 004, 4:05.5 to 5:04.5. Claude first labelled it as an idle wearer. The camera is upside down and probably held, and nothing usable is in view.
- **Reporting:** The write-up gives recall for the three types, and recall with obstructed footage included, so the gap is visible.
- **Would change it:** Evaluators counting obstructed footage as dead in their main score.

### 27. No interval shorter than 10 s
- **2026-12-17. Proposed, after Karl asked for a line-by-line check against the brief. Approved by Karl on 2026-12-18 (decision 32).**
- **What we found:** The detector keeps observed spans of 8 s and adds 1 s at each end. At the start or end of a clip only one side can grow, so a row could be as short as 9 s. The brief asks for intervals of 10.0 s or more. None of the 32 clips triggers this.
- **Decision:** Stretch such a span inward until it lasts 10 s. Split a span into two labels only if both parts last at least 10 s.
- **Why:** In 96 test cuts where 10 to 12 s of dead time is cut off by the clip's start or end, 86 were found, and 79 of those came out at 10 s or more. Stretching keeps the rest.
- **Rejected, dropping them:** It would lose 7 of the 86, and missed dead time matters most.
- **Cost:** Up to 1 s of active footage in each such case.
- **These figures are version 1.** The final version finds 88 of the 96 and writes none as a row under 10 s. It finds 167 of 168 spliced spans in the middle of a clip. On a second set of harder sources, a separate agent found the middle of a clip weakest (51 of 63, against 55 at the start and 57 at the end).

### 28. A red-team review before building
- **2026-12-17. Decided by Karl.**
- **Decision:** Independent agents attack the plan, the claims, the labels and the detector. Only findings shown by a run count. What they prove gets fixed, then new agents attack the result.
- **Why:** Claude wrote the plan, the labels and the first report, so its own checks are biased.
- **What held:** The core idea, the headline scores and the labels. A blind labeller agrees with Karl's labels on 99.8% of the seconds where both were sure.
- **What did not:** About 15 wrong numbers, an unfair FFmpeg baseline, steps that could write an invalid row, and several kinds of footage the detector got wrong. `VALIDATION-REPORT.md` lists them.

### 29. Version 2 of the detector
- **2026-12-17. Proposed with the plan. Approved by Karl on 2026-12-18 (decision 32).**
- **Decision:** Keep the design and add six changes: a lower blown-out cutoff for standard-range files, a 10 s bag window, a second change measure with the light level matched, a noise rule, a freeze rule, and joining dead spans up to 10 s apart.
- **Evidence:** On Karl's labels, missed time falls from 27 to 9 s with the same 171 s wrongly flagged. On the blind labels it falls from 111 to 78 s. The joining gives nearly all of that gain. The other five barely change these scores. They are there because the detector failed without them on flicker, noise, short bag spans, freezes and camera B's bright footage.
- **Why more rules are worth it:** The brief names flicker, sensor noise, bags, freezes and overexposed scenes, and the hidden set may hold more of them than these clips do.
- **Cost:** Work of 10 s or less between two dead spans is lost. Analysis takes about twice as long, which adds roughly 2 to 5% to the total run time.
- **Kept, bag texture at 0.7:** 0.6 would cut wrongly flagged dim footage from 13.5% to 8.2% and miss 5 s more. The brief puts missed dead time first, and 0.65 to 0.75 is a flatter stretch.
- **Rejected:** Handling black borders, because no clip has them. Allowing 1 px of tracking movement to cope with shaking surfaces, because FPR rose to 2.6%.
- **Caution:** The fixes were chosen on the same 32 clips they are scored on.

### 30. Stop after two red-team rounds and freeze the design
- **2026-12-17. Decided by Karl.**
- **Decision:** After the second round, fix bugs and wrong claims only. No threshold changes, no new rules for unusual cases, no third round.
- **Why:** Every fix is chosen and scored on the same 32 clips. More rounds would raise our scores without showing the tool does better on the hidden set.
- **Bug fixed:** Version 2 treated a missing frame as a frozen picture. It flagged 99 to 100% of active footage at 1 fps and up to 96% at 2 fps. Now a slot without a new frame keeps the last measured change, and counts as frozen only after more than 2 s. After the fix, 0% is flagged from 1 to 10 fps, and the spans on the 32 clips are unchanged.
- **All six version 2 changes stay.** Each was removed in turn. Only the longer join changes the score on the clips. The other five each fix a case the brief names, in real encoded files.
- **Noise rule, the closest call:** it raises FPR on heavily grainy active footage from 0.45% to 1.05%. Without it a grainy covered lens is found 25% of the time, against 100%. The brief names high-ISO noise and puts missed dead time first, so it stays.
- **Claims:** about 310 reproduced, 13 wrong and 12 overstated, all corrected. Two speed figures with no saved result were removed, and the decode speed table was measured again.
- **Known limits, not fixed:** dim work, low-contrast work, grainy active footage, work of 10 s or less between two dead spans, very bright dead scenes on standard-range video, shaking surfaces. The plan's risk table gives the numbers.
- **What to expect on new footage:** 99.3 to 99.6% recall at 1.8 to 2.1% FPR, from tuning without the clip being scored. Version 2's gain over version 1 is not proven there.

### 31. Keep Python, and track speed options without building them
- **2026-12-18. Decided by Karl.**
- **Decision:** Change nothing in the frozen design for speed. The options and their limits are listed in the plan under "Speed options", and go in the write-up's speed against accuracy table.
- **Why Python stays:** Decoding takes about 90% of the processing time and already runs in FFmpeg's C code through PyAV. Our own analysis is about 10% (88 s against 866 s of decoding over the 5 hours, in CPU time summed over 18 workers), and most of that is OpenCV and NumPy. Rewriting it in Rust or C could gain 10% at most, and would cost build time and the simple install.
- **The one real option:** decoding keyframes plus one frame between them, about 1.3x in an early test. It needs speed and accuracy measured again, so it waits until the main tool is finished.
- **Rejected:** skipping all B-frames (recall falls to 95.8%), and GPU or hardware decoding (the brief asks for CPU).
- **Would change it:** an evaluation machine so slow that the tool falls near 10x realtime.

### 32. Plan approved, climbing section cut
- **2026-12-18. Decided by Karl.**
- **Decision:** Build the plan as frozen. The write-up has no climbing section.
- **Why the section goes:** The brief does not ask for it, and the write-up is limited to two pages.
- **Also approved:** Publishing the four planning documents to the public repo, and merging Claude's own pull requests once a separate agent has run and passed them.

### 33. Build the modules in parallel, each checked against the prototype
- **2026-12-18. Decided by Karl.**
- **Decision:** The plan's build steps 1 to 3 rebuilt the detector in three stages (version 1 without Tier 2, then Tier 2, then version 2), each with a score to hit. They are replaced by four modules built at the same time: decode, signals, rules and evaluate. Each must give the same output as the validation prototype on all 32 clips before it merges. Steps 4 to 7 are unchanged.
- **Why:** The deadline is December 22, and the four modules only meet at three data shapes. Matching the prototype array by array is also a stricter check than hitting a score, because two errors that cancel in the score still show up in the arrays.
- **What makes it safe:** The data shapes and the threshold values are fixed first, in one pull request, and no two workers edit the same file. The design stays frozen: a worker that suspects a prototype bug reports it and does not fix it.
- **Cost:** The version 1 score (95.8% at 0.8%) is no longer reproduced by the shipped code. It stays in `VALIDATION-REPORT.md` as history.
- **Would change it:** A module that cannot match the prototype. Then the mismatch is explained before anything merges.

### 34. Module boundaries, the label rule and the label file
- **2026-12-18. Decided during the build.**
- **Three shapes cross module boundaries** (`deadtime/types.py`): the decoded samples, one set of per-slot signals, and a labelled segment. The cut between signals and rules is the prototype's own, so each side can be checked against it alone.
- **Rejected, raw measures in and every threshold applied in `rules.py`:** Tier 2 has to know which samples are ambiguous before it tracks points, so the still test cannot move out of `signals.py` without tracking every sample. The threshold values still live in `rules.py`, and `signals.py` reads them from there.
- **Label rule, made exact:** The plan says a segment is split where its label changes, if both parts last 10 s. Each sample gets a class: `black` if the 30 s rolling median brightness is below 45, otherwise `frozen` if the 5 s rolling median of the whole-frame change is below 0.02, otherwise `still_dead`. Within a segment, the shortest run under 10 s is merged into its longer neighbour, and this repeats until every part lasts 10 s or one part is left. The frozen test uses the freeze rule's own measure, so a segment found by that rule is labelled by it.
- **`labels.csv`:** Every clip is covered from 0 to its length, so the scorer needs no video files. Rows are `active`, `still_dead`, `black`, `obstructed` or `leave_out`. Active rows may carry a category (`steady`, `dim`, `bright`, `idle_worn`) for the per-category false positive rates. `leave_out` seconds are not scored. `obstructed` seconds are left out of the main score and counted as dead in the second one (decision 26).
- **Checked:** the file gives the same label for every second as the reviewed labels used in validation (0 of 18,246 seconds differ).
- **Removed from the plan:** the figure "230 s in version 2" in the blown-out pixel row. No saved result supports it.

### 35. What the build settled that the plan left open
- **2026-12-18. Decided during the build.** None of these changes a threshold or a rule.
- **Result:** the four modules each matched the prototype on all 32 clips, and the one command gives 99.85% recall at 1.41% FPR (9 s missed, 171 s wrongly flagged), the same as the prototype. Two runs write identical files.
- **Truncated files:** a file counts as truncated when its packets end more than 2 s before the length in its header. Its length is then the end of the last decoded frame. The 2 s margin keeps intact 1 fps files from being treated as cut.
- **Frames that outlast the header:** if the last sample's 0.5 s slot starts at or after the header's length, the length becomes the end of the last frame, so no sample falls outside the clip. Found in review, in AVI files and in files with uneven timing.
- **Video that is not 8-bit:** converted to 8-bit grey without stretching the pixel range. The prototype could not read 10-bit video at all.
- **Files with no length in the header** (Matroska): the length is the end of the last decoded frame. **Rejected:** using the whole file's length instead. It counts audio and start offsets, and gave wrong lengths and false warnings on intact files.
- **Damage warnings:** a frame the decoder flags as corrupt counts as damage, as well as a packet that fails to decode. **Known limit:** when a Matroska reader skips damaged data with no error and no flag, nothing is printed. Transport streams have the same limit.
- **Clips under 5 s:** the prototype crashed on them. The tool returns no segments, as the plan says for any clip under 10 s.
- **Label accuracy is counted over every found dead second:** 5791 of 5942 (97.46%). The prototype's loop skipped the first second of three spans that start on a half second, which gave 5788 of 5939. Same percentage.

### 36. A constant white picture is flagged as frozen
- **2026-12-18. Decided by Karl.**
- **What we found:** The synthetic tests, rebuilt for the shipped tool, flag the white-out case. The validation report said it was ignored. That was true in version 1 and the table was not run again. Version 2 added the freeze rule, and a picture that is fully white for 20 s has no change between samples, so the rule fires. The final prototype does the same on the report's own file, so the tool matches the frozen design.
- **Decision:** Leave it. This is intended behaviour: a picture that is pure white and does not change for 10 s is a frozen picture, and the freeze check should catch it. The validation report is corrected. The old expectation of "ignore" came from version 1, which had no freeze rule, and from writing the case as a stand-in for overexposed work.
- **The one caveat:** if every pixel clipped to white for 10 s while the wearer kept working, the tool could not tell that from a freeze.
- **Why:** The design is frozen (decision 30), and this is the freeze rule doing what it was built to do. A picture with no detail that does not change for 10 s has nothing usable in it. Real overexposed work is not constant: none of the 1153 s of it in the clips is flagged.
- **Rejected, exempting blown-out frames from the freeze rule:** a new rule, chosen on one synthetic case, after the freeze.
- **Also found:** a freeze that has been re-encoded can have its first seconds labelled `still_dead`, because the encoder keeps refining the still picture for a few seconds. The span is still found. Only the label differs.
- **Would change it:** Evaluators counting a constant white-out as active footage.

### 37. Measured speed of the shipped tool
- **2026-12-18. Measured.**
- **Result:** On an Apple M5 Max (18 cores, 64 GB), the 5.07 hours of clips take 65.3 s with 18 workers (median of 5 runs, range 60.5 to 67.5 s), which is 280 times realtime. With one worker they take 625.8 s (median of 3 runs, range 607.1 to 661.0 s), which is 29 times realtime. The brief asks for at least 10.
- **How:** the shipped command on the 32 clips, timed by the command itself. Every run's output was compared with the reference file and was identical, so each run did the full work.
- **What limits it:** decoding. It was about 90% of the prototype's CPU time. Eighteen workers give about 9.6 times the speed of one, not 18. The likely reasons, not measured: the chip's 18 cores are of two kinds with different speeds, and the workers share memory bandwidth.
- **Caveat:** another job used the machine on and off during the runs. An earlier set of five 18-worker runs, with a stray process holding one core, took 67.1 to 69.1 s.
- **`predictions.csv`** in the repo is the output of these runs.

### 38. Grow each dead stretch over its calm edges
- **2026-12-20. Decided by Karl.**
- **Decision:** Before dead slots are joined into spans, a slot counts as calm when it is already dead or its background change is under 3.0. Each run of calm slots that holds at least 8 s of stillness becomes dead as a whole. Stillness counts only the still test, the light-matched still test and the freeze rule, so a span found only by the bag rule or the noise rule does not grow.
- **Why:** The tool flagged only the fully still middle of a dead stretch and cut off its edges, where the camera settles, the light flickers or a hand reaches in. On the 106 unseen clips, no rule fired on 91% of the missed seconds. Missed dead time is the costliest error in the brief.
- **Evidence, 106 unseen clips (98.3 hours) against Karl's reviewed labels:** recall rises from 98.35% to 99.33%, and missed seconds fall from 340 to 138. The false-flag rate stays at 0.44%. The two values were chosen on a held-out check of this footage.
- **On the 32 development clips:** recall rises from 99.85% to 99.87% (9 to 8 s missed). FPR rises from 1.41% to 1.91% (171 to 232 s wrongly flagged). All 61 new wrongly flagged seconds are steady-head work in clip 012, whose four short flagged pieces grow into two longer spans. Steady-head FPR rises from 4.04% to 9.08%.
- **Tested and not adopted:** requiring dark-scene flags to last 90 s. On the unseen set it cut wrongly flagged seconds from 1,462 to 472, but it dropped three real dead stretches and lowered recall in 13 of 40 held-out splits.
- **Freeze:** decision 30 froze the design for the first build. This rule comes after it, on footage the thresholds were not fitted on.
- **`predictions.csv`** in the repo is now the output with this rule.

### 39. Name a stretch `black` only when it is dim and shows no detail
- **2026-12-20. Decided by Karl.**
- **Decision:** A slot is named `black` when its 30 s rolling median brightness is under 70 and its 30 s rolling median texture is under 1.0. Otherwise it is `frozen` if the freeze measure says so, and `still_dead` if not, as before. This replaces the brightness test below 45 in decision 34. The flagged seconds do not change, only their names.
- **Why:** Brightness alone named dim scenes that are clearly visible and unchanging `black`. One unseen clip had 38 minutes of a camera lying on a dim floor named `black`. In the brief, `black` is a lens covered, face-down in darkness, or in a bag or pocket, with no scene to make out. `still_dead` is a camera put down, with the scene visible and unchanging. Scoring is dead against active, and recall per label is reported as a diagnostic.
- **Evidence, share of found dead seconds given the right name:** on the 106 unseen clips, 85.31% before and 96.65% after (17,464 and 19,785 of 20,470 s). On the 32 development clips, 97.46% before and 98.67% after (5792 and 5864 of 5943 s). All 72 gained seconds are one covered lens in clip 008, named `still_dead` before and `black` now. Recall (5943 of 5951 s) and active FPR (232 of 12159 s) do not change.
- **Limits:** The two thresholds were fitted on the labelled intervals of both sets, with no held-out check. The result is sensitive to the texture threshold: 0.7 gives 88.87% on the unseen set, and 0.8 gives 93.85%. Scenes too dark to show detail are still named `black`, although a person can make out the scene.
- **Correction to decision 38:** It says a span found only by the bag rule or the noise rule does not grow. Such a span does not grow by itself, but it is grown along with a calm run that holds 8 s of stillness.
- **`predictions.csv`** in the repo is now the output with this rule.

### 40. Publish the unseen labels and score them with the repo's evaluator
- **2026-12-20. Measured.**
- **Decision:** Commit Karl's reviewed labels for the 106 unseen clips as `labels-unseen.csv`, and the final version's output on them as `predictions-unseen.csv`. The README and the write-up quote `tools/evaluate.py` on this pair.
- **How the labels were made:** the first version ran on all 106 clips and flagged 118 intervals. Karl went through every clip in a timeline editor, kept, corrected or deleted each interval, and added missed dead time. He deleted 59 outright. Independent AI reviewers re-checked 110 intervals from frames with 30 s of context: the 51 in his labels, kept, corrected or added, and the 59 he deleted outright. All 98.3 hours were swept at one frame per 3 s (1,174 contact sheets) for unmarked dead time. The 17 strongest candidates were settled at one frame per second by measuring movement: a put-down camera moved under 0.5 px in 5 s, a worn one 1 to 60 px. 11 were a worn camera held still, and none added dead time outside the labels. The review changed 14 of Karl's labels: 8 boundary moves of 3 to 20 s (56 s in all) and 6 type fixes.
- **Bias:** the labels started from the first version's output and could lean toward it. The sweep checks for missed stretches, and the independent re-check of every interval checks boundaries and types.
- **File format:** the same as `labels.csv`. Every clip was reviewed, so time with no label is `active`. The 653 s that Karl gave a note instead of a label (`custom` in the editor) become `leave_out`, and the notes are not published. Counted as active instead, they would raise FPR from 0.44% to 0.49%. Each clip's length is read from its file header, as the tool does. The active rows have no category.
- **Result, final version:** recall 99.33% (139 of 20,609 dead seconds missed), active FPR 0.44% (1,455 of 332,096 s), precision 93.36%, F1 96.25%. With ±3 s tolerance: 99.44% and 0.43%. Right label on 96.64% of found dead seconds (19,783 of 20,470).
- **Result, first version** (its output, not committed, scored on the same labels): recall 98.34% (342 s missed), FPR 0.44% (1,455 s), precision 93.30%, right label 85.24% (17,275 of 20,267 s).
- **Small differences from decisions 38 and 39:** those were scored in half-second slots by a private script, and the evaluator scores whole seconds. For example, the first version's missed time is 342 s here and 340 s there. The evaluator's figures replace them.
- **How the two rule changes were checked before merge:** an agent that did not write each change reran it. For the growth rule (decision 38), it compared `_grow` with its own plain-loop version on 5,243 random and edge cases with 0 mismatches, confirmed that each of six deliberately broken versions of the rule failed a test, and reproduced `predictions.csv` byte for byte. For the naming rule (decision 39), it compared the flagged spans of the new and the previous `rules.py` on 5,000 random cases with 0 mismatches, while the labels differed in 1,888 of them, and reproduced `predictions.csv` byte for byte. The write-up rounds both to about 5,000 cases each.
- **Checked from the saved measurements:** the final rules, replayed on the signals saved from the first runs, give both committed prediction files byte for byte. Without the bag rule, the unseen clips would have 462 wrongly flagged seconds instead of 1,455 and 144 more missed, and recall on the development clips would fall from 99.87% to 96.14%. The 203 dead seconds that growth gains on the unseen clips come from 7 clips, 130 s of them from `vid_033.mp4`. In the held-out check, growth at 3.0 was part of the picked setting in 33 of 40 splits.
- **Speed, measured again on the final version:** on the same Apple M5 Max, the 32 development clips take 61.5 s with 18 workers (median of 3 runs, range 59.0 to 62.5 s), 297 times realtime, and 603.4 s with one worker (one run), 30 times. Nothing else heavy ran. Every run wrote a file identical to `predictions.csv`. The 106 unseen clips (353,959 s) take 1,361.4 s with 18 workers (one run), 260 times realtime, and the output is identical to `predictions-unseen.csv`. Decision 37's runs (65.3 s and 625.8 s) shared the machine with another job.

### 41. The evaluator counts `frozen` labels as dead time
- **2026-12-21. Fixed after an outside review.**
- **What was wrong:** `tools/evaluate.py` listed only `still_dead` and `black` as dead labels. A labels row of type `frozen` was left out of every score, the same as `leave_out`. Its seconds counted as neither found nor missed, and the recall per label and the label accuracy skipped them.
- **Fix:** `frozen` is the third dead label. Both scores count it as dead time, and it has its own line under recall per label.
- **No reported figure changed.** Neither `labels.csv` nor `labels-unseen.csv` has a `frozen` row. On both pairs, the only change to the output is the new line `frozen 0.00% (0 of 0 s)`.
