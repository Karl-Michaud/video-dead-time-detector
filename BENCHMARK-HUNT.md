# Benchmark hunt for egocentric dead-time detection

Searched on 2026-12-16. The goal was to find an external dataset, repo or paper that can score a detector for sustained dead time (10 s or longer) in head-worn video. Dead time covers three classes. `still_dead` is a camera put down and motionless, even when bystanders, flicker, noise or a burned-in clock still move. `black` is a covered lens, pocket or bag, possibly with light leaks. `frozen` is repeated identical frames. The detector must not flag steady-head hand work, usable dim work or overexposed outdoor work. Scoring is per-second binary recall, precision, F1 and active false positive rate.

## Verdict

Nothing fits. No public dataset, repo or paper found here labels sustained still, black or frozen intervals in head-worn video. None gives per-second labels for any of the three dead classes in egocentric footage.

The closest material falls into three groups.

1. Curated head-worn datasets with dead time already cut out. HubEgo-100K is the best of these. It can give hard negatives for active false positive rate and nothing for recall.
2. Unlabelled raw head-worn footage. Egocentric-10K and Egocentric-100K are the main sources. They could be mined for dead spans, but someone would have to label them by hand.
3. Non-egocentric test material with exact labels. FFmpeg FATE, BVI-Artefact, UHCTD and LIVE stall videos have labels, but the cameras are fixed, the spans are under 10 s, or the effects are synthetic. Under this task's taxonomy a fixed CCTV camera is itself `still_dead`, so tamper datasets have the wrong negatives.

The benchmark has to be built in house. See the last section.

## Candidates

Licence terms come from the licence page or document named in the link column, read on 2026-12-16. "Opened" means I read the dataset or licence page itself, not only a search snippet.

| Candidate | Link | Licence (source) | Access | What it gives | What it lacks for this task | Verdict |
|---|---|---|---|---|---|---|
| HubEgo-100K | huggingface.co/datasets/HubLabs/HubEgo-100K, arXiv 2611.21938 | CC BY 4.0, "including commercial use" (HF card, opened) | Gated HF form | 30,120 h released so far, 216,372 episodes, median 4.9 min. Head-mounted phone, 1080p, IMU at about 100 Hz. The curation removes "footage not worn on the head" and keeps on-task stretches (96.9% on-task, hours-weighted). Per-episode `frames_repeated`, `frame_gaps_over_1_5x` and `on_task_share` fields. Mostly workplace hand work. | No dead labels. Dead time was removed before release, so it has no positives. `frames_repeated` counts re-encode duplicates, not sustained freezes. About 3.1% of kept time is model-estimated off-task, so some idle spans may remain. | Partly usable, for hard negatives only (active false positive rate on steady-head work). A 5 h sample is about 60 episodes and about 20 GB, using 122 TB / 30,120 h, about 4 GB per hour. Whether single episodes can be fetched without whole shards is unverified. |
| Egocentric-10K | huggingface.co/datasets/builddotai/Egocentric-10K | Apache 2.0 (HF card, opened) | Gated HF click-through, shares HF contact info | 10,000 h of factory head-cam video, 1080p, 30 fps, H.265, 192,900 clips with a median of 180 s, about 4.7 h per worker. WebDataset shards of up to 1 GB. 18 TB in total. | No annotations beyond technical metadata. The card says nothing on whether idle or camera-off time was removed. Not verified either way. | Partly usable as raw material. It could be mined for `still_dead` and `black` candidates, which then need hand labels. It could also serve as hard negatives after a spot check. 5 h is 100 clips, about 9 GB at 1.8 GB per hour. |
| Egocentric-100K | huggingface.co/datasets/builddotai/Egocentric-100K | Apache 2.0 (HF card, opened) | Gated HF click-through | 100,405 h, 2.0 M clips with a median of 180 s, fisheye head-cam with intrinsics. Only 456x256. 25 TB. | Same gaps as Egocentric-10K. The low resolution differs from the target footage. | Partly usable on the same terms as Egocentric-10K. About 0.25 GB per hour, so 5 h is about 1.3 GB. |
| Egocentric-10K-Evaluation | huggingface.co/datasets/builddotai/Egocentric-10K-Evaluation | Apache 2.0 (HF card, opened) | Listed as open, about 5.5 GB parquet | 30,000 single frames from Egocentric-10K, Ego4D and EPIC-KITCHENS. Gemini-labelled `hand_count` and `active_labor`. | Single frames, no time axis, no dead classes. | Not usable. |
| Ego2Robot factory episodes | huggingface.co/datasets/msunbot1/ego2robot-factory-episodes | Apache 2.0, inherited (HF card, opened) | Open | 50 episodes from Egocentric-10K after a "motion + hand visibility" quality filter. | 860 MB. Filtered output only, with no rejected spans or thresholds. | Not usable. |
| Ego4D | ego4d-data.org, licence at ego4d-data.org/pdfs/Ego4D-Licenses-Draft.pdf | Ego4D licence agreement (PDF, opened). Allows use to "research, develop, train, evaluate" detection technology for "commercial or noncommercial product development". No redistribution, and no data may "appear in or be visible in any program, dataset, or product". | Signed per-organisation agreement | 3,670 h of head-worn video. `ego4d.json` has `redacted_intervals` (start and end per span), `has_redacted_regions` and `has_imu` (metadata page, opened). About 836 h have IMU, per secondary papers, unverified. | No idle, off-body or unusable labels. What fills a redacted interval in the released video is unverified. If it is blank frames, it is a synthetic `black` case with no light leaks. IMU could give weak `still_dead` labels, but that is our own derived label, not a benchmark. | Not usable as is. Possible raw source for IMU-derived still labels. |
| Ego-Exo4D | ego4d-data.org, licence at ego4d-data.org/pdfs/Ego-Exo4D-Model-License.pdf | Ego-Exo4D licence agreement with Carnegie Mellon (PDF, opened). Same purpose clause as Ego4D. | Signed agreement | Curated skilled-activity takes with Aria glasses. | Takes are trimmed to the activity. No dead labels. | Not usable. |
| EPIC-KITCHENS-100 | epic-kitchens.github.io/2025 | CC BY-NC 4.0, with commercial licences by email (project page, opened) | Download script or torrent | 100 h of head-mounted GoPro kitchen video. Extended sequences ship gyroscope and accelerometer data. 1.1 TB original, 740 GB extended. | Action labels only. No idle or camera-down labels. Non-commercial. | Not usable. |
| HD-EPIC | hd-epic.github.io, data.bris.ac.uk/data/dataset/3cqb5b81wk2dc2379fx1mrxh47 | Conflicting, from search snippets only. The Bristol repository says CC BY 4.0 and the project page says CC BY-NC 4.0. Not opened. | Download tool | 41 h of Aria kitchen video, 115.5 GB as mp4. | No dead labels. | Not usable. |
| Aria Everyday Activities | projectaria.com/datasets/aea/license/ | Meta dataset licence. "Non-commercial research" only, no distribution of the dataset or derived works (licence page, opened). | Email sign-up | Aria glasses recordings with IMU. | No dead labels. Licence bars commercial product work. | Not usable. |
| Nymeria | huggingface.co/datasets/projectaria/Nymeria | CC BY-NC 4.0 (HF card, opened) | Email sign-up | 300 h, 1,200 sequences, Aria glasses IMU plus a full-body inertial suit. In principle, still glasses on a moving body would mark glasses-off time. | No dead labels. Non-commercial. Download size not stated (the card shows 40.2 MB of metadata). | Not usable. |
| EgoLife | egolife-ai.github.io, arXiv 2503.03803 | Unverified | HF collection | 6 people wore Aria glasses for a week, about 8 h per day. 266 h "retained" out of about 300 h. | No dead labels. The dropped footage is not described. | Not usable. |
| EgoREACH | irvlutd.github.io/EgoREACH, arXiv 2612.17667 | Not stated for the data | Release announced, not checked | 433 h selected from 609 h of stereo head-cam work video. Selection requires gyroscope-consistent rotation and a hand visible at least every 2 s. | Rejected spans and reason codes not said to be released. | Not usable. |
| EgoLive | arXiv 2604.23570 | CC BY 4.0 shown for the paper only | No data link on the abstract page | Head-mounted task video. | No dead labels described. | Not usable. |
| EgoBlur | projectaria.com/tools/egoblur, huggingface.co/projectaria/EgoBlur | Apache 2.0 (from search snippets, not opened) | Open | Face and licence-plate detector models. | Not a video dataset. | Not usable. |
| NTCIR Lifelog | research.nii.ac.jp/ntcir/permission/ntcir-12/perm-en-Lifelog.html | Signed organisation and individual agreements, research only (search snippet, form text unverified) | Email request | Wearable-camera still images, about one every 20 to 30 s. | Not video. No wear labels. | Not usable. |
| SenseCam and lifelog non-wear work | e.g. vision.cornell.edu/se3/wp-content/uploads/2014/11/icip14_sensecam1.pdf | n/a | n/a | Papers on lifelog image quality and context. | No released camera-off-body or non-wear dataset was found. | Not usable. |
| Accelerometer non-wear (DETACH, Syed et al.) | zenodo.org/records/6557609, PMC9925815 | Code on Zenodo, licence not checked | Open code | Validated non-wear algorithms for wrist accelerometers. | No video. Ground-truth data not confirmed public. | Not usable. Method idea only, for IMU-equipped cameras. |
| UHCTD | pmantini.github.io/profile/projects/uhctd/ | UHCTD agreement (Google Form, opened). Bars redistribution, modification and commercial use without approval, and needs written approval to publish more than 20 images. | Agreement form | 26 GB from two fixed outdoor CCTV cameras, with synthetic covered, defocused and moved tampering. About 65K tampered frames out of about 250K. | Fixed cameras, so under this task's taxonomy every frame is `still_dead`. The covering is synthetic. Restrictive licence. | Not usable. |
| VizWiz-QualityIssues | arXiv 2003.12511 | Unverified | Unverified | 39,181 phone photos by blind users, labelled for blur, dark, bright and finger obstruction. | Still images, handheld. | Not usable. |
| VIABench | arXiv 2607.14660, github.com/MCG-NJU/VIABench | CC BY 4.0 for the paper | Data "will be released" | First-person videos from visually impaired users. | The abstract lists no obstruction task. Data not out. | Not usable. |
| Lens-occlusion streaming paper | arXiv 2607.14760 | CC BY 4.0 for the paper | No data link | 320 controlled occlusion sequences, with UHCTD as a diagnostic. | No release found. Fixed cameras. | Not usable. |
| FFmpeg FATE | github.com/FFmpeg/FFmpeg, tests/fate/filter-video.mak | LGPL/GPL code | Open | Tests for `freezedetect`, `blackdetect`, `blackframe` and `mpdecimate` on generated lavfi sources (`color=black`, `testsrc2`, `mptestsrc`) lasting 0.2 to 10 s. | Synthetic patterns, no real footage, no egocentric content. | Not usable as a benchmark. Useful as a pattern for unit tests. |
| QCTools and AV Artifact Atlas | github.com/bavc/qctools | GPLv3 and BSD tool (snippet) | Open | QC tool and an artifact catalogue. | No labelled sample set with freeze or black spans found. | Not usable. |
| LIVE Mobile Stall Video Database-II | live.ece.utexas.edu/research/LIVEStallStudy/liveMobile.html | "Permission is hereby granted, without written agreement and without license or royalty fees" with citation (page, opened) | Google Form | 174 videos with 26 stall patterns. | Non-egocentric streaming content. Stall rendering, lengths and per-video timestamps are not stated on the page. Playback stalls are not encoder freezes. | Not usable. |
| BVI-Artefact | chenfeng-bristol.github.io/BVI-Artefact/, arXiv 2312.08859 | Not stated for the data | Registration form | 480 sequences with frame-level labels for synthetic black frames and dropped (repeated) frames. | Sequences last only 5 to 10 s, under the 10 s floor. Professional content, not egocentric. | Not usable. |
| MVTamperBench | huggingface.co/datasets/Srikant86/MVTamperBench | MIT in card metadata, with a note pointing to MVBench terms | Open, 163 GB | 1 s black-mask and repetition tampers placed mid-video. | 1 s spans, mixed sources, no timestamps. | Not usable. |
| VQEG HD freeze sequences | via arXiv 1411.1705 | Not checked | Not checked | 28 sequences with packet-loss freezes and DMOS scores. | Quality scores, not span labels. | Not usable. |
| GitHub detectors | e.g. kymeraj/FDUtility, hasanhalacli/video-black-frame-detection, chandan54/Camera-Tampering-Detection-using-Opencv-Python, NormanTrinh/camera_tamper_detection | Mostly none, some MIT | Open | Small black-frame, freeze and tamper scripts. | I listed the files of five repos. None ships labelled test video. NormanTrinh ships the OpenCV `vtest.avi` sample with no span labels. | Not usable. |
| Curation pipelines | JoyAI-RA 0.5 (arXiv 2608.05674), NeMo Curator motion filter (docs.nvidia.com/nemo/curator), Ego Guidance (arXiv 2611.13685) | NeMo licence unverified | Docs | JoyAI-RA screens for "black, corrupted, or blurred frames" and "prolonged static segments". NeMo drops clips below a global mean motion score of 0.00098. | No labelled data or rejected spans released. | Not usable as a benchmark. Thresholds are a reference for baselines. |

## Not verified

- What Ego4D shows inside a `redacted_intervals` span, and the 836 h IMU figure, which comes from secondary papers.
- Whether Egocentric-10K or Egocentric-100K contain natural dead time. The cards say nothing on curation.
- Whether single HubEgo-100K episodes can be downloaded without whole shards.
- The HD-EPIC licence, because the two sources conflict.
- The licences of EgoLife, VizWiz-QualityIssues, BVI-Artefact and NeMo Curator.
- Stall lengths and rendering in LIVE Mobile Stall-II.
- The NTCIR Lifelog agreement text.
- Blog-only claims about Egocentric-1M, EgoDex and EgoVerse, which I did not use.

## Search log

Web searches in the order run, with the main result:

1. `egocentric video dataset annotations camera not worn off-body idle segments`. Ego4D, EPIC-KITCHENS, HD-EPIC and Ego-Exo4D overviews. No dataset labels off-body or idle spans.
2. `Egocentric-10K dataset factory video license huggingface`. Build AI cards (10K, 100K, Evaluation), the Voxel51 subset and Ego2Robot.
3. `UHCTD camera tampering detection dataset covered defocus moved license`. The UHCTD page and agreement form, and arXiv 2607.14760.
4. `wearable camera non-wear detection lifelogging SenseCam images dataset`. SenseCam papers and LSC/NTCIR lifelog. No non-wear dataset.
5. `Ego4D redacted segments blurred removed video "redacted" annotation metadata`. Nothing official. A follow-up GitHub code search of facebookresearch/Ego4d found `redacted_intervals` in a notebook, which led to the metadata page.
6. `video freeze detection dataset labelled frozen frames black frames ground truth`. VQEG HD (DMOS only), patents and FFmpeg `freezedetect`. No labelled set.
7. `egocentric robot learning data curation filter static clips camera not moving pipeline`. Ego Guidance, Zeva-Ego, LVP-1M, ACE-Ego-0, JoyAI-RA 0.5 and EgoThinker. Filters only, no labels.
8. `FFmpeg FATE samples freezedetect blackdetect test files`. Pointed at `tests/fate`. I read `filter-video.mak` and found synthetic lavfi sources only.
9. `JoyAI-RA 0.5 data pipeline black corrupted frames prolonged static segments filtering`. Confirmed the screening sentence. No release. Also found NeMo Curator motion-filter docs.
10. `github detect still frozen black segments video dataset annotated test videos`. Apify Video QC, AWS Rekognition and BrokenVideos (AI-generated artifacts). None fits.
11. `NTCIR lifelog dataset license access agreement images wearable camera`. Signed agreements, still images.
12. `Ego4D canonical video redacted component replaced black frames`. No answer. This stays unverified.
13. `EPIC-KITCHENS-100 license CC BY-NC 4.0 download size raw videos`. Licence confirmed on the project page.
14. `Project Aria Everyday Activities dataset license Nymeria dataset license`. Licence pages found and opened.
15. `camera occlusion detection dataset lens covered dirty lens video benchmark public`. Occluded nuScenes, OROS, VSLAM lens failures (all synthetic or driving), VIABench and a Roboflow image set.
16. `egocentric video quality assessment dataset unusable frames wearable camera blur occlusion labels`. ESVQA (MOS), EgoBlind (VQA) and EgoVSR. No unusable-span labels.
17. `HD-EPIC dataset license download size hours`. Size found, licence conflict found.
18. `Ego4D narrations "puts down the camera" OR "removes the camera" OR "camera on the table"`. No hits. Narrations would need a local full-text search after download.
19. `EgoBlur dataset release license egocentric face license plate evaluation`. A model, not data.
20. `body-worn camera footage dataset idle stationary camera segments annotation police bodycam`. EgoPolice and OpenBWC. No idle labels.
21. `2025 2026 egocentric dataset household factory release hours license (...)`. Egocentric-100K, IndEgo, OpenEgo, EgoLive, vendor sample sets and a blog list. No dead labels.
22. `LIVE Mobile Stall Video Database II stalls rebuffering positions durations download license`. Stall database page opened.
23. `QCTools sample test files freeze black frames AV Artifact Atlas example clips license`. No sample set. Led to BVI-Artefact.
24. `EgoLife dataset Aria glasses week-long recording license hours glasses removed gaps`. 266 of about 300 h retained, gaps not described.
25. `NeMo Curator video motion filter static clips threshold global mean motion`. Thresholds found.
26. `Aria Everyday Activities AEA license agreement commercial use distribution`. Licence page opened.
27. `"gaps" ego4d.json metadata canonical video gaps between components blank`. Nothing.
28. `Build AI Egocentric-10K curation idle footage removed hand visibility filtering blog`. No curation statement found.
29. `lifelogging wearable camera detect when camera not worn removed placed on table automatic classification`. Only SenseCam sensor descriptions.
30. `VizWiz image quality issues dataset blur dark obstruction labels license`. Image-level labels. Licence not found.
31. `Ego4D IMU subset hours has_imu accelerometer head-mounted camera stationary detection`. The 836 h IMU figure from secondary papers. Led to HubEgo-100K.
32. `accelerometer non-wear detection ground truth dataset open (Syed 2020 OR Vert 2022) DETACH algorithm`. DETACH code on Zenodo. No video.
33. `"head-mounted" camera video "camera removed" OR "camera off" OR "taken off" annotations dataset egocentric segment labels non-usable` (extended mode). EgoREACH, EgoHome and EPIC-KITCHENS. No camera-off label anywhere.
34. `camera tampering dataset real recorded covered lens video sequences temporal ground truth public download (not UHCTD)`. Roboflow images, the Bremen IoT poster and MVTamperBench. None fits.

GitHub searches through `gh`: repos matching `frozen frame detection`, `freeze detection video`, `black frame detection`, `camera tampering detection`, `static video detection`, `camera covered detection` and `dead time video`. I listed the files of five of the hits. None ships labelled video. A code search for `redacted` in facebookresearch/Ego4d found `redacted_intervals` and `is_redacted`.

Pages opened: the Egocentric-10K, -100K and -10K-Evaluation cards, Ego2Robot, the Voxel51 subset, the HubEgo-100K card and paper, the Ego4D videos and metadata docs, the Ego4D and Ego-Exo4D licence PDFs (text extracted locally), the EPIC-KITCHENS 2025 page, the AEA licence, the Nymeria card, the UHCTD page and agreement form, the LIVE Stall-II page, the BVI-Artefact page and paper, the MVTamperBench card, and the arXiv abstracts for VIABench, 2607.14760, EgoLive, JoyAI-RA 0.5 and EgoREACH.

## What to use instead

1. **Hand-label the 32 provided clips.** This is the only footage that matches the target cameras, the burned-in clocks and the hard negatives. Label per second with dead or active, the dead subtype, and a hard-negative tag (steady-head, dim, overexposed). Split by clip into a tuning set and a held-out set, so one number estimates performance on the hidden set.
2. **Build synthetic cases with exact ground truth for `frozen` and `black`.** Use ffmpeg to splice 10 to 60 s runs of a repeated frame into active footage. Splice dark segments with added sensor noise and a bright light-leak band. Overlay a ticking `drawtext` clock on frozen and still segments. These check each mechanism and its edge cases. They do not measure real-world accuracy.
3. **Record a short controlled set for `still_dead` and `black`.** Put the camera down on a desk while people walk past, under flickering light, and in a pocket and a bag. Write down the start and end times as you record. Thirty to sixty minutes covers every listed edge case.
4. **Use HubEgo-100K for active false positive rate on unseen cameras.** Its licence is CC BY 4.0 and allows commercial use. Its curation removed footage not worn on the head. Spot-check a 5 h sample of about 20 GB, then count any flagged second as a false positive. Egocentric-10K is the fallback under Apache 2.0, after a spot check, because its curation is not stated.
5. **Run FFmpeg `blackdetect` and `freezedetect` as baselines, not as ground truth.** They give a speed and accuracy floor to compare against.
