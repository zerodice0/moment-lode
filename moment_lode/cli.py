import argparse
import sys
from pathlib import Path
from typing import List

from .analysis import (
    FrameAnalysis,
    analyses_to_dicts,
    build_prompt,
    clips_to_dicts,
    group_clips,
    mock_analysis,
    normalize_analysis,
)
from .ollama_client import OllamaClient, OllamaError
from .report import format_time, write_html_report, write_json_report
from .video import sample_frames


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="moment-lode",
        description="Find easily missed interesting scenes in a video with a local Ollama vision model.",
    )
    parser.add_argument("video", type=Path, help="Video file to analyze.")
    parser.add_argument("--domain", choices=["general", "game", "scuba"], default="general")
    parser.add_argument("--model", default="gemma4:e4b", help="Local Ollama model name.")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--every", type=float, default=8.0, help="Sample one frame every N seconds.")
    parser.add_argument("--max-frames", type=int, default=60, help="Maximum frames to analyze.")
    parser.add_argument("--width", type=int, default=896, help="Sampled frame width in pixels.")
    parser.add_argument("--threshold", type=float, default=7.0, help="Minimum score for suggested clips.")
    parser.add_argument("--clip-pad", type=float, default=4.0, help="Seconds around a selected frame.")
    parser.add_argument("--merge-gap", type=float, default=6.0, help="Merge clips separated by this many seconds.")
    parser.add_argument("--context", default="", help="Extra hints about the video or what to look for.")
    parser.add_argument("--output", type=Path, default=Path("moment_lode_report"))
    parser.add_argument("--mock", action="store_true", help="Verify the pipeline without calling Ollama.")
    return parser


def analyze(args: argparse.Namespace) -> int:
    video = args.video.expanduser().resolve()
    if not video.exists():
        print(f"Video not found: {video}", file=sys.stderr)
        return 2

    output_dir = args.output.expanduser().resolve()
    frames_dir = output_dir / "frames"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Sampling frames from {video}")
    frames = sample_frames(
        video_path=video,
        frames_dir=frames_dir,
        every_seconds=args.every,
        max_frames=args.max_frames,
        width=args.width,
    )
    if not frames:
        print("No frames were sampled.", file=sys.stderr)
        return 1

    client = OllamaClient(args.ollama_url)
    analyses: List[FrameAnalysis] = []

    for index, frame in enumerate(frames, start=1):
        print(f"[{index}/{len(frames)}] Analyzing {format_time(frame.timestamp)}")
        if args.mock:
            analyses.append(mock_analysis(frame.timestamp, frame.path, args.domain))
            continue

        prompt = build_prompt(args.domain, frame.timestamp, args.context)
        try:
            raw = client.analyze_image(args.model, prompt, frame.path)
        except OllamaError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        analyses.append(normalize_analysis(raw, frame.timestamp, frame.path))

    clips = group_clips(
        analyses=analyses,
        threshold=args.threshold,
        clip_pad=args.clip_pad,
        merge_gap=args.merge_gap,
    )
    payload = {
        "video": str(video),
        "model": args.model if not args.mock else "mock",
        "domain": args.domain,
        "settings": {
            "every": args.every,
            "max_frames": args.max_frames,
            "width": args.width,
            "threshold": args.threshold,
            "clip_pad": args.clip_pad,
            "merge_gap": args.merge_gap,
            "context": args.context,
        },
        "clips": clips_to_dicts(clips),
        "analyses": analyses_to_dicts(analyses),
    }

    json_path = output_dir / "report.json"
    html_path = output_dir / "report.html"
    write_json_report(json_path, payload)
    write_html_report(html_path, payload)

    print("")
    print(f"Wrote {json_path}")
    print(f"Wrote {html_path}")
    if clips:
        print("Top suggested clips:")
        for clip in sorted(clips, key=lambda item: item.top_score, reverse=True)[:5]:
            print(
                f"- {format_time(clip.start)} - {format_time(clip.end)} "
                f"score {clip.top_score:.1f}: {clip.summary}"
            )
    else:
        print("No clips crossed the threshold.")
    return 0


def main(argv: List[str] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return analyze(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
