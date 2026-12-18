import csv
import os
import subprocess
import sys

import numpy as np
import pytest

from test_decode import HEIGHT, WIDTH, write_video


def run(folder, out, *extra, env=None):
    return subprocess.run(
        [sys.executable, "-m", "deadtime", str(folder), "--out", str(out), *extra],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
    )


def make_clips(folder):
    rng = np.random.default_rng(0)
    still = rng.integers(0, 256, (HEIGHT, WIDTH), dtype=np.uint8)
    write_video(folder / "b_still.mp4", [still] * 300, fps=10)
    moving = [rng.integers(0, 256, (HEIGHT, WIDTH), dtype=np.uint8) for _ in range(300)]
    write_video(folder / "a_moving.mp4", moving, fps=10)
    (folder / "c_broken.mp4").write_text("not a video")
    (folder / "notes.txt").write_text("ignored")


def test_writes_rows_for_dead_clips_only_and_survives_a_broken_file(tmp_path):
    make_clips(tmp_path)
    out = tmp_path / "predictions.csv"

    result = run(tmp_path, out, "--workers", "2")

    assert result.returncode == 1
    assert "c_broken.mp4" in result.stderr
    assert "notes.txt" not in result.stderr
    assert "realtime" in result.stdout
    lines = out.read_text().splitlines()
    assert lines[0] == "clip,start_s,end_s,label"
    rows = list(csv.DictReader(lines))
    assert {row["clip"] for row in rows} == {"b_still.mp4"}
    for row in rows:
        start, end = float(row["start_s"]), float(row["end_s"])
        assert row["start_s"] == f"{start:.1f}" and row["end_s"] == f"{end:.1f}"
        assert 0 <= start < end <= 30.0
        assert end - start >= 10.0
        assert row["label"] in {"still_dead", "black", "frozen"}


def test_two_runs_write_identical_files(tmp_path):
    make_clips(tmp_path)
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"

    run(tmp_path, first, "--workers", "2")
    run(tmp_path, second, "--workers", "1")

    assert first.read_bytes() == second.read_bytes()


def test_folder_without_videos_is_an_error(tmp_path):
    result = run(tmp_path, tmp_path / "predictions.csv")

    assert result.returncode == 1
    assert "no video files" in result.stderr


@pytest.mark.parametrize("out", ["missing/predictions.csv", "missing/../predictions.csv", "."])
def test_unwritable_output_path_is_reported_before_any_clip_runs(tmp_path, out):
    make_clips(tmp_path)

    result = run(tmp_path, tmp_path / out)

    assert result.returncode == 1
    assert "cannot write" in result.stderr
    assert "Traceback" not in result.stderr
    assert "realtime" not in result.stdout


def still_clip(path):
    frame = np.random.default_rng(0).integers(0, 256, (HEIGHT, WIDTH), dtype=np.uint8)
    return write_video(path, [frame] * 300, fps=10)


def test_hidden_files_are_not_clips(tmp_path):
    still_clip(tmp_path / "clip.mp4")
    (tmp_path / "._clip.mp4").write_bytes(b"resource fork left by a file copy")

    result = run(tmp_path, tmp_path / "predictions.csv")

    assert result.returncode == 0
    assert result.stderr.count("error:") == 0


def test_csv_is_utf8_whatever_the_locale(tmp_path):
    still_clip(tmp_path / "日本.mp4")
    out = tmp_path / "predictions.csv"

    result = run(tmp_path, out, env={**os.environ, "LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"})

    assert result.returncode == 0, result.stderr
    assert "日本.mp4" in out.read_text(encoding="utf-8")
