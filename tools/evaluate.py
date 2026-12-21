"""Score a predictions.csv against labels.csv, second by second.

Usage: python tools/evaluate.py predictions.csv labels.csv
"""

import csv
import sys
from collections import defaultdict

import numpy as np

TOLERANCE_S = 3
DEAD_LABELS = ("still_dead", "black", "frozen")
CATEGORIES = ("steady", "dim", "bright", "idle_worn")


class Clip:
    """Per-second truth label, category and predicted label for one clip."""

    def __init__(self, label_rows, prediction_rows):
        n = int(label_rows[-1][1])
        self.truth = fill(n, label_rows, "active")
        self.category = fill(n, [(s, e, c) for s, e, _, c in label_rows], "")
        self.predicted = fill(n, prediction_rows, "")
        self.flagged = self.predicted != ""


def fill(n, rows, default):
    """Second t takes the value of the row whose [start, end) holds t + 0.5."""
    values = np.full(n, default, dtype=object)
    middles = np.arange(n) + 0.5
    for start, end, value, *_ in rows:
        values[(middles >= start) & (middles < end)] = value
    return values


def read_rows(path, fields):
    rows = defaultdict(list)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            start, end = float(row["start_s"]), float(row["end_s"])
            rows[row["clip"]].append((start, end, *(row[k] for k in fields)))
    return rows


def truth_codes(clip, dead):
    """1 for dead, 0 for active, -1 for seconds that are not scored."""
    y = np.full(len(clip.truth), -1)
    y[clip.truth == "active"] = 0
    y[np.isin(clip.truth, dead)] = 1
    return y


def tolerance_mask(y):
    """False for seconds within the tolerance of any change in y, unscored values included."""
    keep = np.ones(len(y), bool)
    for i in np.flatnonzero(np.diff(y)) + 1:
        keep[max(0, i - TOLERANCE_S) : i + TOLERANCE_S] = False
    return keep


def score(clips, dead, tolerant):
    tp = fn = fp = tn = 0
    for clip in clips:
        y = truth_codes(clip, dead)
        scored = y >= 0
        if tolerant:
            scored &= tolerance_mask(y)
        p = clip.flagged
        tp += int((p & (y == 1) & scored).sum())
        fn += int((~p & (y == 1) & scored).sum())
        fp += int((p & (y == 0) & scored).sum())
        tn += int((~p & (y == 0) & scored).sum())
    recall = tp / max(tp + fn, 1)
    precision = tp / max(tp + fp, 1)
    return {
        "recall": recall,
        "fnr": fn / max(tp + fn, 1),
        "precision": precision,
        "f1": 2 * precision * recall / max(precision + recall, 1e-9),
        "fpr": fp / max(fp + tn, 1),
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
    }


def share(hits, total):
    return f"{100 * hits / max(total, 1):6.2f}%  ({hits} of {total} s)"


def format_score(s):
    dead, active = s["tp"] + s["fn"], s["fp"] + s["tn"]
    return [
        f"    recall      {share(s['tp'], dead)}",
        f"    FNR         {share(s['fn'], dead)}",
        f"    precision   {share(s['tp'], s['tp'] + s['fp'])}",
        f"    F1          {100 * s['f1']:6.2f}%",
        f"    active FPR  {share(s['fp'], active)}",
        f"    missed {s['fn']} s, wrongly flagged {s['fp']} s, dead {dead} s, active {active} s",
    ]


def evaluate(predictions_path, labels_path):
    """Return the report as a list of lines. Raises ValueError for a predicted clip not in the labels."""
    labels = read_rows(labels_path, ("label", "category"))
    predictions = read_rows(predictions_path, ("label",))
    unknown = sorted(set(predictions) - set(labels))
    if unknown:
        raise ValueError(f"clips in predictions but not in labels: {', '.join(unknown)}")
    clips = [Clip(labels[name], predictions.get(name, [])) for name in labels]

    lines = [f"{len(clips)} clips, {sum(len(c.truth) for c in clips)} s"]
    for title, dead in (
        ("Three types (obstructed not scored)", DEAD_LABELS),
        ("Obstructed counted as dead", DEAD_LABELS + ("obstructed",)),
    ):
        for tolerant in (False, True):
            lines += ["", f"{title}, {'±3.0 s tolerance' if tolerant else 'strict'}"]
            lines += format_score(score(clips, dead, tolerant))

    lines += ["", "Recall per label, strict"]
    for label in DEAD_LABELS:
        found = sum(int((c.flagged & (c.truth == label)).sum()) for c in clips)
        total = sum(int((c.truth == label).sum()) for c in clips)
        lines.append(f"    {label:11s} {share(found, total)}")

    lines += ["", "Active FPR per category, strict"]
    for category in CATEGORIES:
        in_category = [(c.truth == "active") & (c.category == category) for c in clips]
        flagged = sum(int((c.flagged & m).sum()) for c, m in zip(clips, in_category))
        total = sum(int(m.sum()) for m in in_category)
        lines.append(f"    {category:11s} {share(flagged, total)}")

    obstructed = [c.truth == "obstructed" for c in clips]
    flagged = sum(int((c.flagged & m).sum()) for c, m in zip(clips, obstructed))
    lines += ["", f"Obstructed seconds flagged: {share(flagged, sum(int(m.sum()) for m in obstructed))}"]

    found = [c.flagged & np.isin(c.truth, DEAD_LABELS) for c in clips]
    right = sum(int((c.predicted == c.truth)[m].sum()) for c, m in zip(clips, found))
    total = sum(int(m.sum()) for m in found)
    lines.append(f"Label right on found dead seconds: {share(right, total)}")
    return lines


def main(argv):
    if len(argv) != 2:
        print("usage: python tools/evaluate.py predictions.csv labels.csv", file=sys.stderr)
        return 2
    try:
        lines = evaluate(*argv)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
