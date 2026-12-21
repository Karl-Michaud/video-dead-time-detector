import subprocess
import sys
from pathlib import Path

EVALUATE = Path(__file__).parent.parent / "tools" / "evaluate.py"
MAIN_STRICT = "Three types (obstructed not scored), strict"
MAIN_TOLERANT = "Three types (obstructed not scored), ±3.0 s tolerance"
SECOND_STRICT = "Obstructed counted as dead, strict"


def run(tmp_path, labels, predictions):
    (tmp_path / "labels.csv").write_text("clip,start_s,end_s,label,category\n" + labels)
    (tmp_path / "predictions.csv").write_text("clip,start_s,end_s,label\n" + predictions)
    return subprocess.run(
        [sys.executable, EVALUATE, tmp_path / "predictions.csv", tmp_path / "labels.csv"],
        capture_output=True,
        text=True,
    )


def section(tmp_path, labels, predictions, title):
    """The lines under a heading, with runs of spaces collapsed."""
    result = run(tmp_path, labels, predictions)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    start = lines.index(title) + 1
    end = lines.index("", start) if "" in lines[start:] else len(lines)
    return [" ".join(line.split()) for line in lines[start:end]]


def test_a_second_is_covered_when_its_middle_is_in_the_row(tmp_path):
    labels = "c.mp4,0,10,active,\nc.mp4,10,20,still_dead,\n"
    out = section(tmp_path, labels, "c.mp4,9.5,19.5,still_dead\n", MAIN_STRICT)
    assert "recall 90.00% (9 of 10 s)" in out
    assert "missed 1 s, wrongly flagged 1 s, dead 10 s, active 10 s" in out


def test_main_metrics_on_a_hand_checked_case(tmp_path):
    labels = "c.mp4,0,10,active,\nc.mp4,10,30,black,\n"
    out = section(tmp_path, labels, "c.mp4,8,24,black\n", MAIN_STRICT)
    assert out == [
        "recall 70.00% (14 of 20 s)",
        "FNR 30.00% (6 of 20 s)",
        "precision 87.50% (14 of 16 s)",
        "F1 77.78%",
        "active FPR 20.00% (2 of 10 s)",
        "missed 6 s, wrongly flagged 2 s, dead 20 s, active 10 s",
    ]


def test_leave_out_seconds_are_not_scored(tmp_path):
    labels = "c.mp4,0,10,active,\nc.mp4,10,20,leave_out,\nc.mp4,20,30,still_dead,\n"
    out = section(tmp_path, labels, "c.mp4,10,20,still_dead\n", MAIN_STRICT)
    assert "missed 10 s, wrongly flagged 0 s, dead 10 s, active 10 s" in out


def test_obstructed_is_scored_only_in_the_second_score(tmp_path):
    labels = "c.mp4,0,10,active,\nc.mp4,10,20,obstructed,\nc.mp4,20,30,black,\n"
    predictions = "c.mp4,15,30,black\n"
    main = section(tmp_path, labels, predictions, MAIN_STRICT)
    assert "recall 100.00% (10 of 10 s)" in main
    assert "missed 0 s, wrongly flagged 0 s, dead 10 s, active 10 s" in main
    second = section(tmp_path, labels, predictions, SECOND_STRICT)
    assert "recall 75.00% (15 of 20 s)" in second
    result = run(tmp_path, labels, predictions)
    assert "Obstructed seconds flagged: 50.00% (5 of 10 s)" in " ".join(result.stdout.split())


def test_tolerance_drops_three_seconds_each_side_of_a_change(tmp_path):
    labels = "c.mp4,0,20,active,\nc.mp4,20,40,still_dead,\n"
    predictions = "c.mp4,18,40,still_dead\n"
    strict = section(tmp_path, labels, predictions, MAIN_STRICT)
    assert "missed 0 s, wrongly flagged 2 s, dead 20 s, active 20 s" in strict
    tolerant = section(tmp_path, labels, predictions, MAIN_TOLERANT)
    assert "missed 0 s, wrongly flagged 0 s, dead 17 s, active 17 s" in tolerant


def test_tolerance_also_drops_seconds_next_to_unscored_ones(tmp_path):
    labels = "c.mp4,0,20,active,\nc.mp4,20,30,leave_out,\nc.mp4,30,40,active,\n"
    out = section(tmp_path, labels, "", MAIN_TOLERANT)
    assert "active FPR 0.00% (0 of 24 s)" in out


def test_recall_per_label_and_fpr_per_category(tmp_path):
    labels = (
        "c.mp4,0,10,active,steady\n"
        "c.mp4,10,20,active,dim\n"
        "c.mp4,20,30,active,\n"
        "c.mp4,30,40,still_dead,\n"
        "c.mp4,40,60,black,\n"
    )
    predictions = "c.mp4,5,12,still_dead\nc.mp4,35,50,black\n"
    per_label = section(tmp_path, labels, predictions, "Recall per label, strict")
    assert per_label == [
        "still_dead 50.00% (5 of 10 s)",
        "black 50.00% (10 of 20 s)",
        "frozen 0.00% (0 of 0 s)",
    ]
    per_category = section(tmp_path, labels, predictions, "Active FPR per category, strict")
    assert per_category == [
        "steady 50.00% (5 of 10 s)",
        "dim 20.00% (2 of 10 s)",
        "bright 0.00% (0 of 0 s)",
        "idle_worn 0.00% (0 of 0 s)",
    ]


def test_frozen_labels_are_scored_as_dead(tmp_path):
    labels = "c.mp4,0,10,active,\nc.mp4,10,30,frozen,\n"
    predictions = "c.mp4,15,25,frozen\nc.mp4,25,30,still_dead\n"
    main = section(tmp_path, labels, predictions, MAIN_STRICT)
    assert "recall 75.00% (15 of 20 s)" in main
    assert "missed 5 s, wrongly flagged 0 s, dead 20 s, active 10 s" in main
    per_label = section(tmp_path, labels, predictions, "Recall per label, strict")
    assert "frozen 75.00% (15 of 20 s)" in per_label
    result = run(tmp_path, labels, predictions)
    assert "Label right on found dead seconds: 66.67% (10 of 15 s)" in " ".join(result.stdout.split())


def test_label_accuracy_counts_frozen_as_wrong(tmp_path):
    labels = "c.mp4,0,10,still_dead,\nc.mp4,10,20,black,\nc.mp4,20,30,active,\n"
    predictions = (
        "c.mp4,0,5,still_dead\n"
        "c.mp4,5,10,black\n"
        "c.mp4,10,15,black\n"
        "c.mp4,15,20,frozen\n"
        "c.mp4,20,25,still_dead\n"
    )
    result = run(tmp_path, labels, predictions)
    assert "Label right on found dead seconds: 50.00% (10 of 20 s)" in " ".join(result.stdout.split())


def test_a_clip_without_prediction_rows_is_all_unflagged(tmp_path):
    labels = "a.mp4,0,10,still_dead,\nb.mp4,0,10,black,\n"
    out = section(tmp_path, labels, "a.mp4,0,10,still_dead\n", MAIN_STRICT)
    assert "recall 50.00% (10 of 20 s)" in out


def test_an_unknown_clip_in_predictions_exits_1(tmp_path):
    result = run(tmp_path, "a.mp4,0,10,active,\n", "zzz.mp4,0,10,black\n")
    assert result.returncode == 1
    assert "zzz.mp4" in result.stderr
    assert result.stdout == ""
