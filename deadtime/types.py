"""The data that crosses module boundaries: decode -> signals -> rules."""

from dataclasses import dataclass
from typing import Literal

import numpy as np

SLOT_S = 0.5
"""Length of one sample slot. Sample i covers i * SLOT_S to (i + 1) * SLOT_S seconds."""

FRAME_WIDTH = 320

Label = Literal["still_dead", "black", "frozen"]


@dataclass(frozen=True)
class Samples:
    """The first decoded frame of each slot that has one. Output of decode."""

    slots: np.ndarray
    """int64, shape (k,), strictly increasing. Slot index of each kept frame, counted from the stream's start time."""
    frames: np.ndarray
    """uint8, shape (k, height, FRAME_WIDTH). Brightness plane of each kept frame, pixel values not rescaled."""
    full_range: bool
    """True only if the file declares full colour range."""
    duration: float
    """Seconds of video, ending at the last decoded frame if the file is truncated."""


@dataclass(frozen=True)
class Signals:
    """One value per slot for a clip of n = ceil(duration / SLOT_S) slots. Output of signals.

    A slot with no new frame repeats the previous sample, except in frame_change.
    """

    duration: float
    still: np.ndarray
    """bool, (n,). Tier 1 and Tier 2 verdict on the plain background change."""
    still_matched: np.ndarray
    """bool, (n,). The same verdict on the light-matched background change."""
    change: np.ndarray
    """float64, (n,). Plain background change over 5 s, both ways, after the rolling 60th percentile."""
    short_change: np.ndarray
    """float64, (n,). Plain background change over one slot, after the rolling 40th percentile."""
    frame_change: np.ndarray
    """float64, (n,). Whole-frame change over one slot, unsmoothed. inf until the first slot that shows a new frame.

    A slot with no new frame keeps the last value, and is 0 once the last new frame is more than 2 s old.
    """
    texture: np.ndarray
    """float32, (n,). Median cell texture."""
    brightness: np.ndarray
    """float32, (n,). Median cell brightness."""


@dataclass(frozen=True)
class Segment:
    """One row of predictions.csv, before the clip name is added."""

    start_s: float
    end_s: float
    label: Label
