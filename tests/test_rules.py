import math

import numpy as np
import pytest

from deadtime.rules import segments
from deadtime.types import SLOT_S, Signals


def active(duration=100.0, **overrides):
    """A clip where every rule says active. Overrides are (start_s, end_s, value) per field."""
    n = math.ceil(duration / SLOT_S)
    fields = dict(
        still=np.zeros(n, bool),
        still_matched=np.zeros(n, bool),
        change=np.full(n, 100.0),
        short_change=np.full(n, 1.0),
        frame_change=np.full(n, 5.0),
        texture=np.full(n, 10.0, np.float32),
        brightness=np.full(n, 100.0, np.float32),
    )
    for name, ranges in overrides.items():
        for start, end, value in ranges:
            fields[name][int(start / SLOT_S) : int(end / SLOT_S)] = value
    return Signals(duration=duration, **fields)


def still(*ranges, duration=100.0, **overrides):
    return active(duration, still=[(a, b, True) for a, b in ranges], **overrides)


def run(signals):
    rows = segments(signals)
    floored = math.floor(signals.duration * 10) / 10
    for row in rows:
        assert 0 <= row.start_s < row.end_s <= floored
        assert row.end_s - row.start_s >= 10.0
    assert [r.start_s for r in rows] == sorted(r.start_s for r in rows)
    return [(r.start_s, r.end_s, r.label) for r in rows]


def test_gap_of_2_s_is_joined():
    assert run(still((10, 15), (17, 22))) == [(9.0, 23.0, "still_dead")]


def test_gap_just_over_2_s_is_not_joined():
    assert run(still((10, 15), (17.5, 22.5))) == []


def test_spans_under_8_s_are_dropped():
    assert run(still((20, 28))) == [(19.0, 29.0, "still_dead")]
    assert run(still((20, 27.5))) == []


def test_10_s_join_only_between_spans_that_count_on_their_own():
    assert run(still((20, 28), (38, 46))) == [(19.0, 47.0, "still_dead")]
    assert run(still((20, 28), (38.5, 46.5))) == [(19.0, 29.0, "still_dead"), (37.5, 47.5, "still_dead")]
    assert run(still((20, 28), (33, 38))) == [(19.0, 29.0, "still_dead")]


def test_extension_is_clamped_at_clip_start_and_end():
    assert run(still((0.5, 12.5))) == [(0.0, 13.5, "still_dead")]
    assert run(still((88, 100))) == [(87.0, 100.0, "still_dead")]


def test_short_span_at_clip_start_or_end_is_stretched_inward_to_10_s():
    assert run(still((0, 8))) == [(0.0, 10.0, "still_dead")]
    assert run(still((92, 100))) == [(90.0, 100.0, "still_dead")]


def test_clip_under_10_s_gives_nothing():
    assert run(still((0, 9.9), duration=9.9)) == []
    assert run(still((0, 10), duration=9.99)) == []


def test_duration_with_extra_decimals_is_rounded_down():
    rows = run(still((92, 100.5), duration=100.37))
    assert rows == [(pytest.approx(90.3), 100.3, "still_dead")]
    assert run(still((50, 100.5), duration=100.37)) == [(49.0, 100.3, "still_dead")]


def test_bag_rule_alone():
    signals = active(texture=[(20, 40, 0.5)], brightness=[(20, 40, 50.0)])
    assert run(signals) == [(19.0, 41.0, "still_dead")]


def test_bag_rule_needs_dark_footage():
    assert run(active(texture=[(20, 40, 0.5)])) == []


def test_noise_rule_alone():
    signals = active(change=[(20, 40, 3.0)], short_change=[(20, 40, 3.0)])
    assert run(signals) == [(19.0, 41.0, "still_dead")]


def test_noise_rule_needs_change_close_to_the_short_change():
    assert run(active(change=[(20, 40, 3.0)])) == []


def test_freeze_rule_alone_is_labelled_frozen():
    assert run(active(frame_change=[(20, 40, 0.0)])) == [(19.0, 41.0, "frozen")]


def test_still_matched_alone():
    signals = active(still_matched=[(20, 40, True)])
    assert run(signals) == [(19.0, 41.0, "still_dead")]


def test_dark_footage_is_labelled_black():
    assert run(still((20, 60), brightness=[(0, 100, 20.0)])) == [(19.0, 61.0, "black")]


def test_black_wins_over_frozen():
    signals = active(frame_change=[(20, 60, 0.0)], brightness=[(0, 100, 20.0)])
    assert run(signals) == [(19.0, 61.0, "black")]


def test_split_when_both_parts_last_10_s():
    signals = still((20, 60), brightness=[(20, 40, 20.0)])
    assert run(signals) == [(19.0, 40.0, "black"), (40.0, 61.0, "still_dead")]


def test_no_split_when_one_part_is_under_10_s():
    signals = still((20, 60), brightness=[(0, 56, 20.0)])
    assert run(signals) == [(19.0, 61.0, "black")]


def test_short_middle_run_takes_its_longer_neighbours_label():
    signals = still((20, 80), brightness=[(0, 36, 20.0)], frame_change=[(36, 40, 0.0)])
    assert run(signals) == [(19.0, 36.0, "black"), (36.0, 81.0, "still_dead")]
