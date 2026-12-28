"""Command line interface: shorts-qc VIDEO [VIDEO ...]"""
from __future__ import annotations

import argparse
import json
import sys

from .core import check, predict_views, probe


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
    parser.add_argument("--predict-views", action="store_true",
                        help="also estimate a first-week views range (heuristic)")
    parser.add_argument("--followers", type=int, default=0)
    parser.add_argument("--avg-views", type=float, default=0.0,
                        help="your recent average views per video")
    parser.add_argument("--hook-score", type=float, default=5.0,
                        help="first-2-seconds hook strength, 0-10")
    parser.add_argument("--posts-30d", type=int, default=0,
                        help="videos posted in the last 30 days")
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

    forecasts = [
        predict_views(
            followers=args.followers,
            avg_views=args.avg_views,
            hook_score=args.hook_score,
            duration_s=r.info.duration,
            posts_last_30d=args.posts_30d,
        )
        if args.predict_views else None
        for r in reports
    ]

    if args.json:
        payload = []
        for report, forecast in zip(reports, forecasts):
            item = report.to_dict()
            if forecast is not None:
                item["first_week_views_forecast"] = forecast.to_dict()
            payload.append(item)
        print(json.dumps(payload, indent=2))
    else:
        for report, forecast in zip(reports, forecasts):
            status = "PASS" if report.passed else "FAIL"
            print(f"\n[{status}] {report.info.path}")
            for c in report.checks:
                mark = "ok " if c.ok else "BAD"
                print(f"  {mark} {c.name}: {c.detail}")
            if forecast is not None:
                print(
                    f"  ~  first-week views estimate: {forecast.low:,}-{forecast.high:,} "
                    f"(median ~{forecast.median:,}; {forecast.basis})"
                )

    return 0 if all(r.passed for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
