"""Video file to samples: the first decoded frame of each 0.5 s slot, brightness plane only."""

import math
import os
import sys

import av
import cv2
import numpy as np
from av.video.reformatter import ColorRange

from deadtime.types import FRAME_WIDTH, SLOT_S, Samples

SKIP_FRAME = "NONREF"
DECODE_THREADS = 1
SLOT_EPSILON = 1e-6
TRUNCATION_TOLERANCE_S = 2.0
"""A file is truncated when its packets end this much earlier than the header says."""


def decode(path: str | os.PathLike) -> Samples:
    path = os.fspath(path)
    with av.open(path) as container:
        if not container.streams.video:
            raise ValueError("no video stream")
        stream = container.streams.video[0]
        codec = stream.codec_context
        codec.thread_count = DECODE_THREADS
        codec.skip_frame = SKIP_FRAME

        height = 2 * round(FRAME_WIDTH / 2 * codec.height / codec.width)
        start = stream.start_time or 0
        time_base = float(stream.time_base)

        slots, frames = [], []
        packets_end = 0.0
        frames_end = 0.0
        damaged = 0
        for packet in container.demux(stream):
            if packet.pts is not None:
                packets_end = max(packets_end, (packet.pts + packet.duration - start) * time_base)
            try:
                decoded = packet.decode()
            except av.FFmpegError:
                damaged += 1
                continue
            for frame in decoded:
                # The decoder hides most damage and returns the frame flagged corrupt, with no error.
                damaged += frame.is_corrupt
                frames_end = (frame.pts + frame.duration - start) * time_base
                slot = int((frame.pts - start) * time_base / SLOT_S + SLOT_EPSILON)
                if not slots or slot > slots[-1]:
                    slots.append(slot)
                    frames.append(_brightness(frame, height))

        if not frames:
            raise ValueError("no frames could be decoded")

        if stream.duration:
            header = stream.duration * time_base
        elif container.duration:
            header = container.duration / av.time_base
        else:
            header = None
        truncated = header is not None and header - packets_end > TRUNCATION_TOLERANCE_S
        duration = frames_end if header is None or truncated else header

        problems = []
        if damaged:
            problems.append(f"{damaged} damaged packet(s) or frame(s)")
        if truncated:
            # A demuxer that loses its place after damage reports nothing; the video just ends early.
            problems.append(f"video ends {header - packets_end:.1f} s before the length in its header")
        if problems:
            print(f"warning: {path}: {'; '.join(problems)}", file=sys.stderr)
        if slots[-1] >= math.ceil(duration / SLOT_S):
            duration = frames_end

        return Samples(
            slots=np.array(slots, dtype=np.int64),
            frames=np.stack(frames),
            # Read after decoding: the decoder fills it in from the bitstream.
            full_range=codec.color_range == ColorRange.JPEG,
            duration=duration,
        )


def _brightness(frame: av.VideoFrame, height: int) -> np.ndarray:
    fmt = frame.format
    if not (fmt.is_planar and not fmt.is_rgb and fmt.components[0].bits == 8):
        # FFmpeg treats grey as full range; naming one range on both sides stops it rescaling.
        frame = frame.reformat(format="gray", src_color_range="JPEG", dst_color_range="JPEG")
    plane = frame.planes[0]
    luma = np.frombuffer(plane, np.uint8).reshape(plane.height, plane.line_size)[:, : plane.width]
    return cv2.resize(luma, (FRAME_WIDTH, height), interpolation=cv2.INTER_AREA)
