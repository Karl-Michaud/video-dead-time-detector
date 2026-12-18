import math
from fractions import Fraction

import av
import numpy as np
import pytest

from deadtime.decode import decode
from deadtime.types import FRAME_WIDTH, SLOT_S

WIDTH, HEIGHT = 160, 96
SAMPLE_HEIGHT = 192


def write_video(path, lumas, fps, pix_fmt="yuv420p", start=0, options=None, container_options=None):
    """Encode one frame per brightness plane in `lumas`, with neutral colour."""
    with av.open(str(path), "w", options=container_options or {}) as container:
        stream = container.add_stream("libx264", rate=fps)
        stream.codec_context.width = WIDTH
        stream.codec_context.height = HEIGHT
        stream.codec_context.pix_fmt = pix_fmt
        stream.codec_context.options = options or {}
        for i, luma in enumerate(lumas):
            chroma = np.full((HEIGHT // 2, WIDTH), 512 if luma.dtype == np.uint16 else 128, luma.dtype)
            frame = av.VideoFrame.from_ndarray(np.vstack([luma, chroma]), format=pix_fmt)
            frame.pts = start + i
            frame.time_base = Fraction(1, fps)
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    return path


def flat(value, dtype=np.uint8):
    return np.full((HEIGHT, WIDTH), value, dtype)


def noise(count):
    rng = np.random.default_rng(0)
    return [rng.integers(0, 256, (HEIGHT, WIDTH), dtype=np.uint8) for _ in range(count)]


def every_frame_kept(tmp_path, name, values, fps, **kwargs):
    # No B-frames, so every frame is a reference frame and none is skipped.
    return write_video(tmp_path / name, [flat(v) for v in values], fps, options={"bf": "0"}, **kwargs)


def test_keeps_first_frame_of_each_slot_at_fixed_width(tmp_path):
    path = every_frame_kept(tmp_path, "a.mp4", [16 + i for i in range(90)], fps=30)

    samples = decode(path)

    np.testing.assert_array_equal(samples.slots, np.arange(6))
    assert samples.slots.dtype == np.int64
    assert samples.frames.dtype == np.uint8
    assert samples.frames.shape == (6, SAMPLE_HEIGHT, FRAME_WIDTH)
    np.testing.assert_allclose(samples.frames.mean(axis=(1, 2)), [16 + 15 * s for s in range(6)], atol=1)
    assert samples.duration == 3.0
    assert samples.full_range is False


def test_full_range_only_when_declared(tmp_path):
    path = write_video(tmp_path / "j.mp4", [flat(200)] * 10, fps=10, pix_fmt="yuvj420p")

    assert decode(path).full_range is True


def test_slots_count_from_stream_start_time(tmp_path):
    path = every_frame_kept(tmp_path, "late.mp4", [100] * 90, fps=30, start=300)
    with av.open(str(path)) as container:
        assert container.streams.video[0].start_time > 0

    samples = decode(path)

    np.testing.assert_array_equal(samples.slots, np.arange(6))
    assert samples.duration == 3.0


def test_one_fps_leaves_every_other_slot_empty(tmp_path):
    path = every_frame_kept(tmp_path, "slow.mp4", [100] * 10, fps=1)

    samples = decode(path)

    np.testing.assert_array_equal(samples.slots, np.arange(0, 20, 2))
    assert samples.duration == 10.0


@pytest.mark.parametrize("fps", [1, 2, 3])
def test_intact_file_at_low_frame_rate_keeps_header_duration(tmp_path, fps):
    path = write_video(tmp_path / "slow.mp4", noise(12 * fps), fps)

    assert decode(path).duration == 12.0


def test_truncated_file_ends_at_last_decoded_frame(tmp_path):
    # Header first, so the cut file still opens and still declares the full length.
    path = write_video(tmp_path / "full.mp4", noise(180), fps=30, container_options={"movflags": "faststart"})
    data = path.read_bytes()
    cut = tmp_path / "cut.mp4"
    cut.write_bytes(data[: len(data) // 2])

    samples = decode(cut)

    assert samples.duration < 4.0
    assert math.ceil(samples.duration / SLOT_S) == samples.slots[-1] + 1


def test_damaged_packets_are_skipped_with_one_warning(tmp_path, capfd):
    path = write_video(tmp_path / "ok.mp4", noise(120), fps=30)
    with av.open(str(path)) as container:
        packets = [(p.pos, p.is_keyframe) for p in container.demux() if p.size]
    data = bytearray(path.read_bytes())
    for pos, keyframe in packets[50:52]:
        assert not keyframe
        data[pos : pos + 4] = b"\x7f\xff\xff\xff"  # impossible NAL length
    damaged = tmp_path / "damaged.mp4"
    damaged.write_bytes(data)
    capfd.readouterr()

    samples = decode(damaged)

    warnings = capfd.readouterr().err.splitlines()
    assert len(warnings) == 1
    assert str(damaged) in warnings[0]
    assert samples.slots[-1] == 7
    assert samples.duration == 4.0


def test_ten_bit_video_is_brought_to_eight_bit_without_range_change(tmp_path):
    # 160 of 1023 is 40 of 255. Rescaling limited to full range would give about 28.
    path = write_video(tmp_path / "ten.mp4", [flat(160, np.uint16)] * 10, fps=10, pix_fmt="yuv420p10le")

    samples = decode(path)

    assert samples.frames.dtype == np.uint8
    assert abs(samples.frames.mean() - 40) <= 1


def test_file_without_video_stream_is_rejected(tmp_path):
    path = tmp_path / "audio.mp4"
    with av.open(str(path), "w") as container:
        stream = container.add_stream("aac", rate=8000)
        frame = av.AudioFrame.from_ndarray(np.zeros((1, 1024), np.float32), format="fltp", layout="mono")
        frame.sample_rate = 8000
        frame.pts = 0
        for packet in stream.encode(frame):
            container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)

    with pytest.raises(ValueError, match="no video stream"):
        decode(path)


def test_unreadable_file_is_rejected(tmp_path):
    path = tmp_path / "junk.mp4"
    path.write_bytes(b"not a video" * 100)

    with pytest.raises(av.InvalidDataError):
        decode(path)


def test_damage_the_decoder_hides_still_warns_once(tmp_path, capfd):
    # Here the decoder raises no error: it returns a frame flagged corrupt and carries on.
    path = write_video(tmp_path / "ok.mkv", noise(180), fps=30)
    data = bytearray(path.read_bytes())
    middle = len(data) // 2
    data[middle : middle + 4096] = np.random.default_rng(1).integers(0, 256, 4096, dtype=np.uint8).tobytes()
    damaged = tmp_path / "damaged.mkv"
    damaged.write_bytes(data)
    capfd.readouterr()

    samples = decode(damaged)

    warnings = capfd.readouterr().err.splitlines()
    assert len(warnings) == 1
    assert str(damaged) in warnings[0]
    assert samples.slots[-1] == 11
    assert samples.duration == 6.0


def test_last_sample_lies_inside_the_duration_when_frames_outlast_the_header(tmp_path):
    # AVI numbers these frames from 1, so the last one starts at the header's 3.0 s.
    path = write_video(tmp_path / "late.avi", noise(90), fps=30)

    samples = decode(path)

    assert samples.slots[-1] < math.ceil(samples.duration / SLOT_S)
