"""Whole pipeline on unusual synthetic files: valid rows and the plan's edge case behaviour."""

from fractions import Fraction

import av
import cv2
import numpy as np
import pytest

from deadtime.decode import decode
from deadtime.rules import segments
from deadtime.signals import measure

WIDTH, HEIGHT = 160, 96
TIME_BASE = Fraction(1, 1000)
LABELS = {"still_dead", "black", "frozen"}
X265 = {"preset": "ultrafast", "x265-params": "log-level=error"}
VP9 = {"deadline": "realtime", "cpu-used": "8"}


def write(path, lumas, times, fps, codec="libx264", pix_fmt="yuv420p", options=None,
          container_options=None, rotation=None):
    """Encode one frame per brightness plane, shown at `times` seconds, with neutral colour."""
    ten_bit = pix_fmt.endswith("10le")
    with av.open(str(path), "w", options=container_options or {}) as container:
        stream = container.add_stream(codec, rate=fps)
        if rotation is not None:
            stream.set_display_rotation(rotation)
        context = stream.codec_context
        context.width, context.height, context.pix_fmt = WIDTH, HEIGHT, pix_fmt
        # Finer than 1 / fps, so uneven and late timestamps are kept as given.
        context.time_base = TIME_BASE
        context.options = options or {}
        for luma, time in zip(lumas, times):
            if ten_bit:
                luma = luma.astype(np.uint16) * 4
            chroma = np.full((HEIGHT // 2, WIDTH), 512 if ten_bit else 128, luma.dtype)
            frame = av.VideoFrame.from_ndarray(np.vstack([luma, chroma]), format=pix_fmt)
            frame.pts = round(time / TIME_BASE)
            frame.time_base = TIME_BASE
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return path


def texture(width, seed=0):
    """Soft blobs about 6 px across, grey levels 40 to 215: something to track and to see move."""
    rng = np.random.default_rng(seed)
    small = rng.integers(40, 216, (HEIGHT // 6 + 1, width // 6 + 1)).astype(np.float32)
    return np.clip(cv2.resize(small, (width, HEIGHT), interpolation=cv2.INTER_CUBIC), 0, 255).astype(np.uint8)


def moving(count, step=6, seed=0):
    """The camera pans `step` px per frame across a wide scene."""
    scene = texture(WIDTH + step * count, seed)
    return [scene[:, step * i : step * i + WIDTH] for i in range(count)]


def still(count, seed=1):
    """A fixed scene with sensor noise on every frame."""
    rng = np.random.default_rng(seed)
    scene = texture(WIDTH, seed).astype(np.float32)
    return [np.clip(scene + rng.normal(0, 3, scene.shape), 0, 255).astype(np.uint8) for _ in range(count)]


def steady(fps, seconds, start=0.0):
    return [start + i / fps for i in range(round(fps * seconds))]


def active_still_active(fps, start=0.0):
    """10 s moving, 30 s still from 10 s to 40 s, 10 s moving."""
    lumas = moving(10 * fps, seed=2) + still(30 * fps) + moving(10 * fps, seed=3)
    return lumas, steady(fps, 50, start)


def run(path):
    """Rows for one file, after checking every row against the output contract."""
    samples = decode(path)
    rows = segments(measure(samples))
    for row in rows:
        assert 0 <= row.start_s < row.end_s <= samples.duration
        assert row.end_s - row.start_s >= 10.0
        assert row.label in LABELS
    assert all(a.end_s <= b.start_s for a, b in zip(rows, rows[1:]))
    return rows, samples.duration


def found(rows):
    return sum(row.end_s - row.start_s for row in rows)


def has_encoder(codec):
    try:
        av.Codec(codec, "w")
    except av.FFmpegError:
        return False
    return True


@pytest.mark.parametrize("fps", [1, 2, 3])
def test_active_footage_at_low_frame_rate_is_not_flagged(tmp_path, fps):
    # Version 2 took every empty slot for a frozen picture and flagged this footage (decision 30).
    path = write(tmp_path / "active.mp4", moving(40 * fps), steady(fps, 40), fps)

    rows, _ = run(path)

    assert rows == []


def test_active_footage_with_runs_of_skipped_frames_is_not_flagged(tmp_path):
    # Three B-frames in a row are all skipped, which leaves 1.5 s without a new sample at 2 fps.
    options = {"x264-params": "bframes=3:b-adapt=0:b-pyramid=none"}
    path = write(tmp_path / "active.mp4", moving(80), steady(2, 40), 2, options=options)
    assert max(np.diff(decode(path).slots)) == 4

    rows, _ = run(path)

    assert rows == []


@pytest.mark.parametrize("fps", [1, 2, 3, 15, 60])
def test_still_scene_is_found_at_any_frame_rate(tmp_path, fps):
    path = write(tmp_path / "still.mp4", still(30 * fps), steady(fps, 30), fps)

    rows, duration = run(path)

    assert found(rows) >= duration - 1
    assert {row.label for row in rows} <= {"still_dead", "frozen"}


@pytest.mark.parametrize(
    ("codec", "pix_fmt", "name", "options"),
    [
        ("libx265", "yuv420p", "h265.mp4", X265),
        ("libvpx-vp9", "yuv420p", "vp9.webm", VP9),
        ("libx264", "yuv420p10le", "h264-10bit.mp4", {}),
        ("libx265", "yuv420p10le", "h265-10bit.mp4", X265),
    ],
)
def test_still_scene_is_found_in_other_codecs(tmp_path, codec, pix_fmt, name, options):
    if not has_encoder(codec):
        pytest.skip(f"this PyAV build has no {codec} encoder")
    path = write(tmp_path / name, still(30 * 30), steady(30, 30), 30, codec, pix_fmt, options)

    rows, duration = run(path)

    assert found(rows) >= duration - 1
    assert {row.label for row in rows} <= {"still_dead", "frozen"}


def test_uneven_frame_timing_flags_only_the_still_part(tmp_path):
    lumas, _ = active_still_active(30)
    gaps = np.random.default_rng(4).uniform(0.010, 0.057, len(lumas))
    times = np.concatenate([[0], np.cumsum(gaps[:-1])])
    still_from, still_to = times[300], times[1200]
    path = write(tmp_path / "jitter.mp4", lumas, times, 30)

    rows, _ = run(path)

    assert len(rows) == 1
    assert abs(rows[0].start_s - still_from) <= 1.5
    assert abs(rows[0].end_s - still_to) <= 1.5


def test_long_gap_between_frames_counts_as_frozen(tmp_path):
    lumas = moving(101, seed=2) + moving(100, seed=3)
    times = steady(10, 10.1) + steady(10, 10, start=30)
    path = write(tmp_path / "gap.mp4", lumas, times, 10)

    rows, _ = run(path)

    assert [row.label for row in rows] == ["frozen"]
    assert abs(rows[0].start_s - 10) <= 3
    assert abs(rows[0].end_s - 30) <= 1.5


def test_truncated_active_file_gets_no_dead_tail(tmp_path):
    # Header first, so the cut file still opens and still declares the full 60 s.
    path = write(tmp_path / "full.mp4", moving(600), steady(10, 60), 10,
                 container_options={"movflags": "faststart"})
    data = path.read_bytes()
    cut = tmp_path / "cut.mp4"
    cut.write_bytes(data[: len(data) // 2])

    rows, duration = run(cut)

    assert 10 < duration < 50
    assert rows == []


def test_damage_in_a_still_clip_still_gives_rows(tmp_path, capfd):
    path = write(tmp_path / "ok.mp4", still(400), steady(10, 40), 10)
    with av.open(str(path)) as container:
        packets = [(p.pos, p.size, p.is_keyframe) for p in container.demux() if p.size]
    data = bytearray(path.read_bytes())
    # Reference frames 18 to 22 s in: B-frames are skipped, so damage to them would go unseen.
    referenced = [pos for pos, size, keyframe in packets[180:220] if size > 500 and not keyframe]
    assert len(referenced) >= 3
    for pos in referenced[:3]:
        data[pos : pos + 4] = b"\x7f\xff\xff\xff"  # impossible NAL length
    damaged = tmp_path / "damaged.mp4"
    damaged.write_bytes(data)
    capfd.readouterr()

    rows, duration = run(damaged)

    assert len(capfd.readouterr().err.splitlines()) == 1
    assert found(rows) >= duration - 1


def test_clip_shorter_than_ten_seconds_has_no_segments(tmp_path):
    path = write(tmp_path / "short.mp4", still(95), steady(10, 9.5), 10)

    assert run(path)[0] == []


def test_video_stream_without_frames_is_rejected(tmp_path):
    path = tmp_path / "empty.mp4"
    with av.open(str(path), "w") as container:
        stream = container.add_stream("libx264", rate=10)
        stream.codec_context.width, stream.codec_context.height = WIDTH, HEIGHT
        container.start_encoding()

    with pytest.raises(ValueError):
        decode(path)


def test_times_count_from_the_stream_start(tmp_path):
    lumas, times = active_still_active(10, start=100.0)
    path = write(tmp_path / "late.mp4", lumas, times, 10)
    with av.open(str(path)) as container:
        assert container.streams.video[0].start_time > 0

    rows, _ = run(path)

    assert len(rows) == 1
    assert abs(rows[0].start_s - 10) <= 1.5
    assert abs(rows[0].end_s - 40) <= 1.5


def test_rotation_metadata_is_ignored(tmp_path):
    lumas, times = active_still_active(10)
    plain = write(tmp_path / "plain.mp4", lumas, times, 10)
    turned = write(tmp_path / "turned.mp4", lumas, times, 10, rotation=90)
    with av.open(str(turned)) as container:
        assert next(container.decode(video=0)).rotation == 90

    # The rows alone cannot tell: this scene gives the same rows turned or not.
    assert np.array_equal(decode(turned).frames, decode(plain).frames)
    assert run(turned)[0] == run(plain)[0]
