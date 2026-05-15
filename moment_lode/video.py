import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class SampledFrame:
    timestamp: float
    path: Path


def require_tool(name: str) -> None:
    if not shutil.which(name):
        raise RuntimeError(f"`{name}` is required but was not found on PATH.")


def probe_duration(video_path: Path) -> float:
    require_tool("ffprobe")
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "ffprobe failed.")
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError("Could not read video duration with ffprobe.") from exc


def build_timestamps(duration: float, every_seconds: float, max_frames: int) -> List[float]:
    if duration <= 0:
        return []
    every_seconds = max(0.5, every_seconds)
    max_frames = max(1, max_frames)

    first = min(1.0, duration / 2.0)
    timestamps = []
    current = first
    while current < duration and len(timestamps) < max_frames:
        timestamps.append(round(current, 3))
        current += every_seconds
    return timestamps


def sample_frames(
    video_path: Path,
    frames_dir: Path,
    every_seconds: float,
    max_frames: int,
    width: int,
) -> List[SampledFrame]:
    require_tool("ffmpeg")
    duration = probe_duration(video_path)
    timestamps = build_timestamps(duration, every_seconds, max_frames)
    frames_dir.mkdir(parents=True, exist_ok=True)

    frames: List[SampledFrame] = []
    for index, timestamp in enumerate(timestamps, start=1):
        frame_path = frames_dir / f"frame_{index:04d}_{timestamp:.2f}s.jpg"
        command = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{timestamp:.3f}",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-vf",
            f"scale={width}:-1",
            "-y",
            str(frame_path),
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or f"ffmpeg failed at {timestamp:.2f}s.")
        if frame_path.exists() and frame_path.stat().st_size > 0:
            frames.append(SampledFrame(timestamp=timestamp, path=frame_path))
    return frames
