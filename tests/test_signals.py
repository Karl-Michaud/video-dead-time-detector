import math

import numpy as np
import pytest

from deadtime.signals import measure
from deadtime.types import Samples

HEIGHT = 180  # 6 grid rows of 30 px
WIDTH = 320  # 8 grid columns of 40 px


def surface(width=WIDTH, seed=0):
    """Light that varies across the view under a blocky texture, grey levels 25 to 105."""
    rng = np.random.default_rng(seed)
    light = 50 + 25 * np.sin(2 * np.pi * np.arange(width) / 400)
    blocks = rng.integers(0, 31, (HEIGHT // 4, width // 4)).repeat(4, axis=0).repeat(4, axis=1)
    return light + blocks


def clip(frames, slots=None, duration=None):
    frames = np.clip(np.rint(frames), 0, 255).astype(np.uint8)
    slots = np.arange(len(frames)) if slots is None else np.asarray(slots, dtype=np.int64)
    duration = len(frames) * 0.5 if duration is None else duration
    return Samples(slots=slots, frames=frames, full_range=False, duration=duration)


def every_signal(signals):
    return [signals.still, signals.still_matched, signals.change, signals.short_change,
            signals.frame_change, signals.texture, signals.brightness]


def test_every_signal_has_one_value_per_slot_and_its_declared_type():
    frames = [surface(seed=i) for i in range(13)]
    signals = measure(clip(frames, slots=range(0, 25, 2), duration=12.3))

    assert signals.duration == 12.3
    assert all(len(values) == math.ceil(12.3 / 0.5) for values in every_signal(signals))
    assert signals.still.dtype == signals.still_matched.dtype == bool
    assert signals.change.dtype == signals.short_change.dtype == signals.frame_change.dtype == np.float64
    assert signals.texture.dtype == signals.brightness.dtype == np.float32


def test_a_static_textured_scene_is_still():
    rng = np.random.default_rng(1)
    frames = [surface() + rng.normal(0, 1, (HEIGHT, WIDTH)) for _ in range(40)]
    signals = measure(clip(frames))

    assert signals.still.all()
    assert signals.still_matched.all()


def test_a_scene_that_pans_sideways_is_not_still():
    wide = surface(width=WIDTH + 8 * 40)
    frames = [wide[:, 8 * i : 8 * i + WIDTH] for i in range(40)]
    signals = measure(clip(frames))

    assert not signals.still.any()
    assert not signals.still_matched.any()


def test_a_static_scene_under_changing_light_is_still_by_the_light_matched_measure():
    frames = [surface() * (1.0 if (i // 10) % 2 == 0 else 1.8) for i in range(40)]
    signals = measure(clip(frames))

    assert signals.still_matched.all()
    assert not signals.still.any()


def test_frame_change_holds_across_empty_slots_and_drops_to_zero_after_2_s():
    frames = [surface(seed=i) for i in range(5)]
    signals = measure(clip(frames, slots=[0, 1, 2, 10, 11], duration=6.0))
    change = signals.frame_change

    assert change[0] == np.inf
    assert change[1] > 0 and change[2] > 0
    assert (change[3:7] == change[2]).all()  # up to 2 s since the frame at slot 2
    assert (change[7:10] == 0).all()
    assert change[10] > 0 and change[11] > 0
    assert (signals.texture[3:10] == signals.texture[2]).all()
    assert (signals.brightness[3:10] == signals.brightness[2]).all()


def flickering_top(low, high):
    """Static bottom grid row under five rows of 8 px blocks that flip at random between two levels."""
    rng = np.random.default_rng(2)
    frames = []
    for _ in range(40):
        frame = surface()
        flips = rng.integers(0, 2, (150 // 6, WIDTH // 8)).repeat(6, axis=0).repeat(8, axis=1)
        frame[:150] = np.where(flips, high, low)
        frames.append(frame)
    return clip(frames)


@pytest.mark.parametrize(("low", "high", "still"), [(220, 255, True), (140, 180, False)])
def test_blown_out_cells_are_left_out_of_the_change(low, high, still):
    signals = measure(flickering_top(low, high))

    assert (signals.still == still).all()
    assert (signals.still_matched == still).all()


@pytest.mark.parametrize(("usable_cells", "still"), [(3, False), (4, True)])
def test_a_still_scene_needs_4_cells_that_are_not_blown_out(usable_cells, still):
    frame = np.full((HEIGHT, WIDTH), 230.0)
    frame[150:, : 40 * usable_cells] = surface()[150:, : 40 * usable_cells]
    signals = measure(clip([frame] * 40))

    assert (signals.still == still).all()
    assert (signals.still_matched == still).all()


@pytest.mark.parametrize("duration", [0.5, 1.0, 3.0, 4.5])
def test_a_clip_shorter_than_the_5_s_comparison_is_measured_but_never_still(duration):
    n = math.ceil(duration / 0.5)
    signals = measure(clip([surface()] * n, duration=duration))

    assert all(len(values) == n for values in every_signal(signals))
    assert not signals.still.any()
    assert not signals.still_matched.any()
