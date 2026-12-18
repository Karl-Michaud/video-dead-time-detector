import csv
from collections import defaultdict
from pathlib import Path

LABELS = Path(__file__).parent.parent / "labels.csv"
KNOWN = {"active", "still_dead", "black", "obstructed", "leave_out"}


def test_every_clip_is_covered_from_zero_without_gaps_or_overlaps():
    clips = defaultdict(list)
    with LABELS.open() as f:
        for row in csv.DictReader(f):
            assert row["label"] in KNOWN
            assert not row["category"] or row["label"] == "active"
            clips[row["clip"]].append((float(row["start_s"]), float(row["end_s"])))

    assert len(clips) == 32
    for spans in clips.values():
        assert spans[0][0] == 0.0
        assert all(start < end for start, end in spans)
        assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
