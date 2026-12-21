"""Signals to labelled segments, and every threshold.

IMPLEMENTATION-PLAN.md gives the evidence for each value. The two growth values were added
later, chosen on a held-out check of unseen footage (DECISIONS.md, decision 38). The two black
label values came after them, fitted on labelled footage with no held-out check (decision 39).
"""

import math

import numpy as np
from scipy.ndimage import median_filter

from deadtime.types import SLOT_S, Segment, Signals

STILL_BELOW = 1.0
MOVING_ABOVE = 10.0
POINTS_STAYED_PUT = 0.8
CHANGE_LIMIT_FEW_POINTS = 2.0

BLOWN_OUT_FULL_RANGE = 250
BLOWN_OUT_LIMITED_RANGE = 215
BLOWN_OUT_CELL_SHARE = 0.3

BAG_TEXTURE = 0.7
BAG_BRIGHTNESS = 60.0
BAG_WINDOW_S = 10.0

NOISE_CHANGE = 4.0
NOISE_RATIO = 1.15

FROZEN = 0.02
GROW_CHANGE = 3.0
GROW_MIN_STILL_S = 8.0
BLACK_BRIGHTNESS = 70.0
BLACK_TEXTURE = 1.0

SHORT_JOIN_S = 2.0
MIN_SPAN_S = 8.0
LONG_JOIN_S = 10.0
EXTEND_S = 1.0
MIN_ROW_S = 10.0

BAG_WINDOW = int(BAG_WINDOW_S / SLOT_S) | 1
CHANGE_WINDOW = 11
BLACK_WINDOW = 61
FRAME_CHANGE_CAP = 99.0
JOIN_TOLERANCE_S = 1e-6


def segments(signals: Signals) -> list[Segment]:
    """Dead spans of one clip, split by label, sorted by start."""
    duration = math.floor(signals.duration * 10) / 10
    if duration < MIN_ROW_S:
        return []
    frozen = median_filter(np.minimum(signals.frame_change, FRAME_CHANGE_CAP), CHANGE_WINDOW) < FROZEN
    spans = _spans(_grow(_dead(signals, frozen), signals, frozen), signals.duration, duration)
    black = (median_filter(signals.brightness, BLACK_WINDOW) < BLACK_BRIGHTNESS) & (
        median_filter(signals.texture, BLACK_WINDOW) < BLACK_TEXTURE
    )
    classes = np.where(black, "black", np.where(frozen, "frozen", "still_dead"))
    return [
        Segment(start, end, label)
        for span_start, span_end in spans
        for start, end, label in _label_runs(span_start, span_end, classes)
    ]


def _dead(s: Signals, frozen: np.ndarray) -> np.ndarray:
    noise = (s.change < NOISE_CHANGE) & (s.change < NOISE_RATIO * s.short_change)
    bag = (median_filter(s.texture, BAG_WINDOW) < BAG_TEXTURE) & (s.brightness < BAG_BRIGHTNESS)
    return s.still | s.still_matched | noise | frozen | bag


def _grow(dead: np.ndarray, s: Signals, frozen: np.ndarray) -> np.ndarray:
    """Each calm run that holds GROW_MIN_STILL_S of stillness becomes dead as a whole."""
    calm = dead | (s.change < GROW_CHANGE)
    edges = np.flatnonzero(np.diff(np.r_[0, calm.astype(int), 0]))
    stillness = np.cumsum(np.r_[0, s.still | s.still_matched | frozen])
    grown = dead.copy()
    for a, b in zip(edges[::2], edges[1::2]):
        if (stillness[b] - stillness[a]) * SLOT_S >= GROW_MIN_STILL_S:
            grown[a:b] = True
    return grown


def _spans(dead: np.ndarray, raw_duration: float, duration: float) -> list[list[float]]:
    """Plan step 9. The duration is rounded down only from the extension on, as the plan orders."""
    edges = np.flatnonzero(np.diff(np.r_[0, dead.astype(int), 0]))
    spans = [[a * SLOT_S, min(b * SLOT_S, raw_duration)] for a, b in zip(edges[::2], edges[1::2])]
    spans = [s for s in _join(spans, SHORT_JOIN_S) if s[1] - s[0] >= MIN_SPAN_S - JOIN_TOLERANCE_S]
    spans = _join(spans, LONG_JOIN_S)
    spans = _join([[max(0.0, a - EXTEND_S), min(duration, b + EXTEND_S)] for a, b in spans], 0.0)
    return _join([_stretch(a, b, duration) for a, b in spans], 0.0)


def _join(spans: list[list[float]], gap: float) -> list[list[float]]:
    out: list[list[float]] = []
    for a, b in spans:
        if out and a - out[-1][1] <= gap + JOIN_TOLERANCE_S:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _stretch(a: float, b: float, duration: float) -> list[float]:
    if b - a < MIN_ROW_S and a <= 0:
        return [0.0, MIN_ROW_S]
    if b - a < MIN_ROW_S and b >= duration:
        return [duration - MIN_ROW_S, duration]
    return [a, b]


def _label_runs(start: float, end: float, classes: np.ndarray) -> list[tuple[float, float, str]]:
    """Runs of one class within a span. A run under 10 s joins its longer neighbour."""
    runs: list[list] = []
    for i in range(int(start // SLOT_S), math.ceil(end / SLOT_S)):
        label = str(classes[i])
        if runs and runs[-1][2] == label:
            runs[-1][1] = min(end, (i + 1) * SLOT_S)
        else:
            runs.append([max(start, i * SLOT_S), min(end, (i + 1) * SLOT_S), label])
    while len(runs) > 1:
        k = min(range(len(runs)), key=lambda j: runs[j][1] - runs[j][0])
        if runs[k][1] - runs[k][0] >= MIN_ROW_S - JOIN_TOLERANCE_S:
            break
        neighbours = [j for j in (k - 1, k + 1) if 0 <= j < len(runs)]
        runs[k][2] = runs[max(neighbours, key=lambda j: runs[j][1] - runs[j][0])][2]
        merged = [runs[0]]
        for run in runs[1:]:
            if run[2] == merged[-1][2]:
                merged[-1][1] = run[1]
            else:
                merged.append(run)
        runs = merged
    return [(float(a), float(b), label) for a, b, label in runs]
