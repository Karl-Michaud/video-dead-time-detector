"""The 17 synthetic cases of the validation report, rebuilt from procedural content.

The report's cases put 1280x800 footage around the synthetic middle. Here every frame is drawn
at 320x200, the size the detector samples at, so sizes, speeds and noise are a quarter of the
report's, and the 15 s of active footage on each side is a textured scene under a moving camera.
"""

import functools
import tempfile
from fractions import Fraction
from pathlib import Path

import av
import cv2
import numpy as np
import pytest

from deadtime.decode import decode
from deadtime.rules import segments
from deadtime.signals import measure

W, H, FPS = 320, 200, 30
ACTIVE_S = 15.0
# The report counts a case as flagged when its spans cover at least 80% of the synthetic middle.
FLAGGED = 0.8
# Boundary error is 0.5 s at the median plus smoothing, and each span is extended by 1 s.
BOUNDARY_S = 3.0
NOISE = 0.5
# The report's 3500 and 900 kbit/s at 1280x800, as the same bits per pixel at this size.
BITRATE = 3_500_000 // 16
LOW_BITRATE = 900_000 // 16

# id: (middle seconds, flagged)
CASES = {
    "s01_still_10s": (10, True),
    "s02_still_7s": (7, False),
    "s03_black_leak4": (20, True),
    "s04_black_leak10": (20, True),
    "s05_black_leak10_moving": (20, True),
    "s06_frozen": (20, True),
    "s07_frozen_reencoded": (20, True),
    "s08_known_limit_locked_camera_hand": (20, True),
    "s09_sway_hand": (20, False),
    "s10_still_bystander_3s": (20, True),
    "s11_still_bystander_constant": (20, True),
    "s12_still_clock": (20, True),
    "s13_still_flicker": (20, True),
    "s14_dark_noise": (20, True),
    "s15_cut_inside_dead": (24, True),
    "s16_overexposed_still": (20, True),
    "s17_whiteout": (20, False),
}


def scene(seed, width=W, height=H):
    """A lit surface with blocks, discs and bars, grey levels about 40 to 200."""
    rng = np.random.default_rng(seed)
    x = np.arange(width) / width
    y = np.arange(height)[:, None] / height
    image = 70 + 50 * x + 30 * y + rng.integers(0, 25, (height // 4 + 1, width // 4 + 1)).repeat(4, 0).repeat(4, 1)[:height, :width]
    image = image.astype(np.float32)
    for _ in range(width * height // 2000):
        cx, cy = int(rng.integers(0, width)), int(rng.integers(0, height))
        value = float(rng.integers(20, 220))
        if rng.random() < 0.5:
            cv2.circle(image, (cx, cy), int(rng.integers(3, 15)), value, -1)
        else:
            cv2.rectangle(image, (cx, cy), (cx + int(rng.integers(4, 40)), cy + int(rng.integers(2, 10))), value, -1)
    return cv2.GaussianBlur(image, (3, 3), 0)


def stripes(height, width, period, low, high):
    return np.where(np.arange(height)[:, None] % period < period // 2, low, high) + np.zeros((1, width))


ARM = scene(99, 60, 65) * 0.4 + 120


def hand(frame, i, x0=130, y0=120, ax=15, ay=7.5, w=1.3):
    x = int(x0 + ax * np.sin(2 * np.pi * w * i / FPS))
    y = int(y0 + ay * np.cos(2 * np.pi * 0.7 * w * i / FPS))
    frame[y : y + ARM.shape[0], x : x + ARM.shape[1]] = ARM[: H - y, : W - x]
    return frame


def active(seed, seconds):
    """A head-worn view: the camera wanders over a wide scene while a hand works in front."""
    rng = np.random.default_rng(seed)
    world = scene(seed, 4 * W, 4 * H)
    n = int(seconds * FPS)
    velocity = np.cumsum(rng.normal(0, 1.5, (n, 2)), axis=0)
    velocity = 6 * velocity / np.abs(velocity).max()
    path = np.cumsum(velocity, axis=0)
    path -= path.min(axis=0)
    path *= np.minimum(1, np.array([3 * W, 3 * H]) / np.maximum(path.max(axis=0), 1))
    frames = []
    for i, (x, y) in enumerate(path.astype(int)):
        frame = world[y : y + H, x : x + W].copy()
        frames.append(hand(frame, i, ax=40, ay=20, w=0.7) + rng.normal(0, NOISE, (H, W)))
    return frames


def middle(name, seconds):
    rng = np.random.default_rng(7)
    background = scene(1)
    rows = np.arange(H)[:, None]
    out = []
    for i in range(int(seconds * FPS)):
        t = i / FPS
        f = background.copy()
        sigma = NOISE
        if name in ("s03_black_leak4", "s04_black_leak10", "s05_black_leak10_moving", "s14_dark_noise"):
            f[:] = 6
            share = {"s03_black_leak4": 0.04, "s04_black_leak10": 0.10, "s05_black_leak10_moving": 0.10}.get(name)
            if share:
                cx, cy = (W / 2, H / 2)
                if "moving" in name:
                    cx, cy = W / 2 + 87.5 * np.sin(2 * np.pi * 0.5 * t), H / 2 + 50 * np.sin(2 * np.pi * 0.83 * t)
                hw = int(np.sqrt(share * W * H * 4) / 2)
                hh = hw // 4
                f[max(0, int(cy) - hh) : int(cy) + hh, max(0, int(cx) - hw) : int(cx) + hw] = 220
            if name == "s14_dark_noise":
                sigma = 3.0
        elif name == "s08_known_limit_locked_camera_hand":
            f = hand(f, i)
        elif name == "s09_sway_hand":
            shift = np.float32([[1, 0, 2 * np.sin(2 * np.pi * 0.13 * t)], [0, 1, 2 * np.sin(2 * np.pi * 0.09 * t + 1)]])
            f = hand(cv2.warpAffine(f, shift, (W, H), borderMode=cv2.BORDER_REFLECT), i)
        elif name == "s10_still_bystander_3s" and 8 < t < 11:
            x = int((t - 8) / 3 * 250)
            f[50:175, x : x + 55] = 70
        elif name == "s11_still_bystander_constant":
            x = int(125 + 100 * np.sin(2 * np.pi * 0.15 * t))
            f[50:175, x : x + 55] = stripes(125, 55, 10, 60, 120)[:, : W - x]
        elif name == "s12_still_clock":
            f = clock(f, t)
        elif name == "s13_still_flicker":
            f = f + 10 * np.sin(2 * np.pi * 0.9 * t) + 5 * np.sin(2 * np.pi * 0.23 * t)
        elif name == "s15_cut_inside_dead" and t >= 12:
            f = scene(2)
        elif name == "s16_overexposed_still":
            f = np.where(rows < 0.6 * H, np.inf, f)
        elif name == "s17_whiteout":
            f[:] = np.inf
        if name in ("s06_frozen", "s07_frozen_reencoded") and out:
            out.append(out[-1])
            continue
        out.append(np.where(np.isinf(f), 255, f + rng.normal(0, sigma, (H, W))))
    return out


def clock(frame, t):
    # Drawn at the report's size and shrunk, so the digits are as small as they are there.
    big = np.zeros((60, 400), np.uint8)
    cv2.putText(big, f"2026/10/06 09:40:{int(t):02d}", (0, 40), 0, 0.9, 255, 2)
    small = cv2.resize(big, (100, 15), interpolation=cv2.INTER_AREA).astype(np.float32)
    region = frame[183:198, 220:320]
    frame[183:198, 220:320] = np.maximum(region, small)
    return frame


def encode(path, frames, bitrate):
    with av.open(str(path), "w") as container:
        stream = container.add_stream("libx264", rate=FPS)
        codec = stream.codec_context
        codec.width, codec.height, codec.pix_fmt, codec.bit_rate = W, H, "yuv420p", bitrate
        codec.options = {"preset": "veryfast", "g": "250"}
        for i, luma in enumerate(frames):
            frame = av.VideoFrame.from_ndarray(np.vstack([luma, np.full((H // 2, W), 128, np.uint8)]), format="yuv420p")
            frame.pts, frame.time_base = i, Fraction(1, FPS)
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)


def limited_range(frame):
    """What the report's encoder stored for a full-range grey picture: white at 235, black at 16."""
    return np.rint(16 + np.clip(frame, 0, 255) * 219 / 255).astype(np.uint8)


def reencode(src, dst, bitrate):
    with av.open(str(src)) as container:
        encode(dst, [f.to_ndarray()[:H] for f in container.decode(video=0)], bitrate)


def build(directory, name, seconds):
    frames = active(17, ACTIVE_S) + middle(name, seconds) + active(18, ACTIVE_S)
    path = directory / f"{name}.mp4"
    encode(path, [limited_range(f) for f in frames], BITRATE)
    if name == "s07_frozen_reencoded":
        first, path = path, directory / f"{name}_low.mp4"
        reencode(first, path, LOW_BITRATE)
    return path


@functools.cache
def detect(name):
    with tempfile.TemporaryDirectory() as directory:
        return segments(measure(decode(build(Path(directory), name, CASES[name][0]))))


def coverage(found, start, end):
    return sum(max(0.0, min(s.end_s, end) - max(s.start_s, start)) for s in found) / (end - start)


WHITEOUT = pytest.mark.xfail(
    strict=True,
    reason="The report's 'ignored' is the version 1 result. In the final version the freeze rule "
    "flags a constant white picture as frozen, and the final validation prototype does the same.",
)
REENCODED_LABEL = pytest.mark.xfail(
    strict=True,
    reason="While the encoder settles on the frozen picture, the 0.5 s change stays above 0.02 long "
    "enough that the span's first 10 s are labelled still_dead. The report's own file settles faster.",
)


@pytest.mark.parametrize("name", [pytest.param(n, marks=WHITEOUT if n == "s17_whiteout" else ()) for n in CASES])
def test_synthetic_case_matches_the_validation_report(name):
    seconds, flagged = CASES[name]
    start, end = ACTIVE_S, ACTIVE_S + seconds

    found = detect(name)

    # No span may lie in the active footage alone, whatever the case.
    assert all(s.end_s > start and s.start_s < end for s in found), found
    if not flagged:
        assert found == [], found
        return
    assert coverage(found, start, end) >= FLAGGED, found
    assert abs(found[0].start_s - start) <= BOUNDARY_S, found
    assert abs(found[-1].end_s - end) <= BOUNDARY_S, found


@pytest.mark.parametrize("name", ["s06_frozen", pytest.param("s07_frozen_reencoded", marks=REENCODED_LABEL)])
def test_frozen_cases_are_labelled_frozen(name):
    found = detect(name)

    assert found and {s.label for s in found} == {"frozen"}, found
