"""Command line: python -m deadtime /path/to/clips --out predictions.csv"""

import argparse
import csv
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm"}


def process_clip(path: Path):
    """Returns (clip name, duration, segments, error message)."""
    from deadtime.decode import decode
    from deadtime.rules import segments
    from deadtime.signals import measure

    try:
        samples = decode(path)
        return path.name, samples.duration, segments(measure(samples)), None
    except Exception as error:
        return path.name, 0.0, [], f"{type(error).__name__}: {error}"


def main() -> int:
    parser = argparse.ArgumentParser(prog="deadtime", description="Find dead time in a folder of video clips.")
    parser.add_argument("clips", type=Path, help="folder of video files")
    parser.add_argument("--out", type=Path, required=True, help="CSV file to write")
    parser.add_argument("--workers", type=int, default=os.cpu_count(), help="processes to use (default: all cores)")
    args = parser.parse_args()

    if not args.clips.is_dir():
        print(f"error: {args.clips} is not a folder", file=sys.stderr)
        return 1
    if not args.out.parent.is_dir() or args.out.is_dir():
        print(f"error: cannot write {args.out}: it must be a file in a folder that exists", file=sys.stderr)
        return 1
    paths = sorted(
        p
        for p in args.clips.iterdir()
        if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES and not p.name.startswith(".")
    )
    if not paths:
        print(f"error: no video files in {args.clips}", file=sys.stderr)
        return 1

    workers = max(1, min(args.workers, len(paths)))
    started = time.perf_counter()
    # Worker processes cannot find a function that lives in the module run as __main__,
    # so hand them the copy that is importable by name.
    from deadtime.__main__ import process_clip as importable_process_clip

    results = []
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        futures = [pool.submit(importable_process_clip, path) for path in paths]
        try:
            for path, future in zip(paths, futures):
                try:
                    results.append(future.result())
                except BrokenProcessPool:
                    # A worker killed from outside, by the system for memory or by a decoder crash.
                    results.append((path.name, 0.0, [], "a worker process died before this clip finished"))
        except KeyboardInterrupt:
            # Leaving the block waits for every queued clip, so stop the workers first.
            for process in pool._processes.values():
                process.terminate()
            raise
    elapsed = time.perf_counter() - started

    failed = 0
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["clip", "start_s", "end_s", "label"])
        for name, _, segments, error in results:
            if error:
                failed += 1
                print(f"error: {name}: {error}", file=sys.stderr)
            for segment in segments:
                writer.writerow([name, f"{segment.start_s:.1f}", f"{segment.end_s:.1f}", segment.label])

    video_s = sum(duration for _, duration, _, _ in results)
    print(
        f"{len(paths) - failed} clips, {video_s:.1f} s of video in {elapsed:.1f} s: "
        f"{video_s / elapsed:.1f}x realtime with {workers} workers"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
