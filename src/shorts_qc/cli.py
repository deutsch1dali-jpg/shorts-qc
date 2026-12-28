"""Command line interface: shorts-qc VIDEO [VIDEO ...]"""
from __future__ import annotations

import argparse
import json
import sys

from .core import check, probe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="shorts-qc",
        description="Check vertical short videos (TikTok/Reels/Shorts) before publishing.",
    )
    parser.add_argument("videos", nargs="+", help="video files to check")
    parser.add_argument("--min-duration", type=float, default=3.0)
    parser.add_argument("--max-duration", type=float, default=180.0)
    parser.add_argument("--min-width", type=int, default=720)
    parser.add_argument("--min-height", type=int, default=1280)
    parser.add_argument("--max-size-mb", type=float, default=0.0, help="0 = no limit")
    parser.add_argument("--no-audio-required", action="store_true")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    reports = []
    for video in args.videos:
        try:
            info = probe(video)
        except Exception as exc:  # keep checking the rest of the batch
            print(f"ERROR {video}: {exc}", file=sys.stderr)
            return 2
        reports.append(
            check(
                info,
                min_duration=args.min_duration,
                max_duration=args.max_duration,
                min_width=args.min_width,
                min_height=args.min_height,
                require_audio=not args.no_audio_required,
                max_size_mb=args.max_size_mb,
            )
        )

    if args.json:
        print(json.dumps([r.to_dict() for r in reports], indent=2))
    else:
        for report in reports:
            status = "PASS" if report.passed else "FAIL"
            print(f"\n[{status}] {report.info.path}")
            for c in report.checks:
                mark = "ok " if c.ok else "BAD"
                print(f"  {mark} {c.name}: {c.detail}")

    return 0 if all(r.passed for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
