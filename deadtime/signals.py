"""Decoded samples to one value per slot: background change, stillness, texture and brightness."""

import math

import cv2
import numpy as np
from scipy.ndimage import binary_dilation, median_filter, percentile_filter

from deadtime.rules import (
    BLOWN_OUT_CELL_SHARE,
    BLOWN_OUT_FULL_RANGE,
    BLOWN_OUT_LIMITED_RANGE,
    CHANGE_LIMIT_FEW_POINTS,
    MOVING_ABOVE,
    POINTS_STAYED_PUT,
    STILL_BELOW,
)
from deadtime.types import SLOT_S, Samples, Signals

# One process per clip is the unit of parallelism.
cv2.setNumThreads(1)

GRID = (8, 6)  # columns, rows
MIN_CELLS = 4

LAG = 10  # slots, the 5 s comparison
FREEZE_GAP = 4  # slots without a new frame before the whole-frame change counts as 0
CHANGE_CAP = 1e6
WINDOW = 11  # samples, for both change filters and the Tier 2 median
CHANGE_PERCENTILE = 60
SHORT_CHANGE_PERCENTILE = 40

GAIN_MIN_SPREAD = 4.0  # grey levels
GAIN_LIMITS = (0.5, 2.0)
TRACK_BRIGHT_CELL = 225

TRACK_MARGIN = 6  # samples tracked on each side of an ambiguous one, so the median has data
MAX_POINTS = 200
MIN_POINTS = 12
POINT_QUALITY = 0.01
POINT_MIN_DISTANCE = 7
TRACK_WINDOW = (15, 15)
TRACK_LEVELS = 3
BACK_TRACK_PX = 1.0
STAYED_PUT_PX = 0.5
TOO_FEW_POINTS = -1.0


def measure(samples: Samples) -> Signals:
    n = math.ceil(samples.duration / SLOT_S)
    # The sample shown in each slot: the latest at or before it, and the first one before that.
    shown = np.clip(np.searchsorted(samples.slots, np.arange(n), side="right") - 1, 0, len(samples.slots) - 1)
    frames = samples.frames
    blown_out = BLOWN_OUT_FULL_RANGE if samples.full_range else BLOWN_OUT_LIMITED_RANGE

    blurred = [cv2.GaussianBlur(frame, (3, 3), 0).astype(np.int16) for frame in frames]
    usable = np.array([_cells(frame >= blown_out) for frame in frames]) <= BLOWN_OUT_CELL_SHARE
    cells = np.array([_cells(frame) for frame in frames])
    texture = np.array([np.median(_cells(np.abs(np.diff(b, axis=1)))) for b in blurred])
    brightness = np.median(cells, axis=1)

    def change(now, before, match_light=False):
        ok = usable[now] & usable[before]
        if ok.sum() < MIN_CELLS:
            return np.inf
        if match_light:
            gain = _gain(cells[before][ok], cells[now][ok])
            diff = blurred[now] - gain * blurred[before].astype(np.float32)
            diff -= np.median(diff)
        else:
            diff = blurred[now] - blurred[before]
            diff = diff - np.int16(np.median(diff))  # truncated, as validated
        return np.median(_cells(np.abs(diff))[ok])

    back = np.full(n, np.inf)
    back_matched = np.full(n, np.inf)
    short = np.full(n, np.inf)
    frame_change = np.full(n, np.inf)
    for t in range(1, n):
        now, before = shown[t], shown[t - 1]
        if now != before:
            frame_change[t] = np.abs(blurred[now] - blurred[before]).mean()
        elif t - samples.slots[now] <= FREEZE_GAP:
            frame_change[t] = frame_change[t - 1]
        else:
            frame_change[t] = 0.0
        short[t] = change(now, before)
        if t >= LAG:
            back[t] = change(now, shown[t - LAG])
            back_matched[t] = change(now, shown[t - LAG], match_light=True)

    def track(t, match_light):
        """Share of points that stayed put from slot t - LAG to slot t."""
        if t < LAG or t >= n:
            return TOO_FEW_POINTS
        earlier, now = shown[t - LAG], shown[t]
        first, second = frames[earlier], frames[now]
        if match_light:
            ok = (cells[now] < TRACK_BRIGHT_CELL) & (cells[earlier] < TRACK_BRIGHT_CELL)
            if ok.sum() >= MIN_CELLS:
                gain = _gain(cells[now][ok], cells[earlier][ok])
                offset = np.median(cells[earlier][ok] - gain * cells[now][ok])
                second = np.clip(second * gain + offset, 0, 255).astype(np.uint8)
        points = cv2.goodFeaturesToTrack(first, MAX_POINTS, POINT_QUALITY, POINT_MIN_DISTANCE)
        if points is None or len(points) < MIN_POINTS:
            return TOO_FEW_POINTS
        flow = dict(winSize=TRACK_WINDOW, maxLevel=TRACK_LEVELS)
        moved, found, _ = cv2.calcOpticalFlowPyrLK(first, second, points, None, **flow)
        returned, found_back, _ = cv2.calcOpticalFlowPyrLK(second, first, moved, None, **flow)
        kept = (found.ravel() == 1) & (found_back.ravel() == 1) & (_distance(returned, points) < BACK_TRACK_PX)
        if not kept.any():
            return 0.0
        return float((_distance(moved, points)[kept] < STAYED_PUT_PX).mean())

    def verdict(both_ways, match_light):
        """Tier 1 on the change, and Tier 2 tracking where the change is ambiguous."""
        ambiguous = (both_ways >= STILL_BELOW) & (both_ways < MOVING_ABOVE)
        to_track = binary_dilation(ambiguous, np.ones(2 * TRACK_MARGIN + 1, bool))
        shares = {}

        def share(t):
            if t not in shares:
                shares[t] = track(t, match_light)
            return shares[t]

        stayed = np.full(n, TOO_FEW_POINTS)
        for t in np.flatnonzero(to_track):
            stayed[t] = max(share(t), share(t + LAG))
        stayed = median_filter(stayed, WINDOW)
        tracked_still = np.where(stayed < 0, both_ways < CHANGE_LIMIT_FEW_POINTS, stayed > POINTS_STAYED_PUT)
        return (both_ways < STILL_BELOW) | (ambiguous & tracked_still)

    change_both = _both_ways(back)
    return Signals(
        duration=samples.duration,
        still=verdict(change_both, match_light=False),
        still_matched=verdict(_both_ways(back_matched), match_light=True),
        change=change_both,
        short_change=percentile_filter(np.minimum(short, CHANGE_CAP), SHORT_CHANGE_PERCENTILE, size=WINDOW),
        frame_change=frame_change,
        texture=texture[shown],
        brightness=brightness[shown],
    )


def _cells(image):
    """Mean of each grid cell, row by row."""
    return cv2.resize(image.astype(np.float32), GRID, interpolation=cv2.INTER_AREA).ravel()


def _gain(earlier, later):
    """Slope of later against earlier cell brightness, over the cells that differ most from the median cell."""
    x = earlier - np.median(earlier)
    y = later - np.median(later)
    spread = np.abs(x)
    if spread.max() < GAIN_MIN_SPREAD:
        return 1.0
    most = spread >= max(np.median(spread), 1e-3)  # never divide by a cell that equals the median
    return float(np.clip(np.median(y[most] / x[most]), *GAIN_LIMITS))


def _distance(tracked, points):
    return np.linalg.norm((tracked - points).reshape(-1, 2), axis=1)


def _both_ways(back):
    """Lower of the change 5 s back and 5 s ahead, then a rolling 60th percentile."""
    ahead = np.concatenate([back[LAG:], np.full(min(LAG, len(back)), np.inf)])
    return percentile_filter(np.minimum(np.minimum(back, ahead), CHANGE_CAP), CHANGE_PERCENTILE, size=WINDOW)
