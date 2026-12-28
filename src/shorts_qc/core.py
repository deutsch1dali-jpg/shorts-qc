"""Core probing and rule checks. No third-party dependencies: ffprobe only."""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MediaInfo:
    path: str
    duration: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    has_audio: bool = False
    audio_codec: str = ""
    video_codec: str = ""
    size_bytes: int = 0

    @property
    def aspect(self) -> float:
        return self.width / self.height if self.height else 0.0


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class Report:
    info: MediaInfo
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.ok for c in self.checks)

    def to_dict(self) -> dict:
        return {
            "file": self.info.path,
            "passed": self.passed,
            "duration_s": round(self.info.duration, 3),
            "width": self.info.width,
            "height": self.info.height,
            "fps": round(self.info.fps, 3),
            "has_audio": self.info.has_audio,
            "video_codec": self.info.video_codec,
            "audio_codec": self.info.audio_codec,
            "size_bytes": self.info.size_bytes,
            "checks": [
                {"name": c.name, "ok": c.ok, "detail": c.detail} for c in self.checks
            ],
        }


def _fps(rate: str) -> float:
    try:
        num, den = rate.split("/")
        return float(num) / float(den) if float(den) else 0.0
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(path: str | Path) -> MediaInfo:
    """Read container/stream metadata with ffprobe."""
    if shutil.which("ffprobe") is None:
        raise RuntimeError("ffprobe not found. Install ffmpeg first.")
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    out = subprocess.run(
        [
            "ffprobe", "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", str(p),
        ],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(out.stdout)
    info = MediaInfo(path=str(p), size_bytes=p.stat().st_size)
    info.duration = float(data.get("format", {}).get("duration") or 0)
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video" and not info.width:
            info.width = int(stream.get("width") or 0)
            info.height = int(stream.get("height") or 0)
            info.fps = _fps(stream.get("avg_frame_rate") or "0/1")
            info.video_codec = stream.get("codec_name") or ""
            if not info.duration:
                info.duration = float(stream.get("duration") or 0)
        elif stream.get("codec_type") == "audio" and not info.has_audio:
            info.has_audio = True
            info.audio_codec = stream.get("codec_name") or ""
    return info


def check(
    info: MediaInfo,
    *,
    min_duration: float = 3.0,
    max_duration: float = 180.0,
    min_width: int = 720,
    min_height: int = 1280,
    require_audio: bool = True,
    max_size_mb: float = 0.0,
) -> Report:
    """Run publish-readiness rules for TikTok / Reels / YouTube Shorts."""
    checks: list[Check] = []

    vertical = info.height > info.width
    checks.append(Check("vertical", vertical, f"{info.width}x{info.height}"))

    target = 9 / 16
    close = abs(info.aspect - target) <= 0.02
    checks.append(Check("aspect_9_16", close, f"aspect={info.aspect:.3f} (target 0.562)"))

    res_ok = info.width >= min_width and info.height >= min_height
    checks.append(Check("resolution", res_ok, f"{info.width}x{info.height} (min {min_width}x{min_height})"))

    dur_ok = min_duration <= info.duration <= max_duration
    checks.append(Check("duration", dur_ok, f"{info.duration:.2f}s (allowed {min_duration}-{max_duration}s)"))

    if require_audio:
        checks.append(Check("audio_present", info.has_audio, info.audio_codec or "no audio stream"))

    fps_ok = 24 <= info.fps <= 60
    checks.append(Check("fps", fps_ok, f"{info.fps:.2f} fps (allowed 24-60)"))

    if max_size_mb > 0:
        size_mb = info.size_bytes / 1_000_000
        checks.append(Check("file_size", size_mb <= max_size_mb, f"{size_mb:.2f} MB (max {max_size_mb} MB)"))

    return Report(info=info, checks=checks)


@dataclass
class ViewsForecast:
    low: int
    median: int
    high: int
    basis: str

    def to_dict(self) -> dict:
        return {"low": self.low, "median": self.median, "high": self.high, "basis": self.basis}


def predict_views(
    *,
    followers: int = 0,
    avg_views: float = 0.0,
    hook_score: float = 5.0,
    duration_s: float = 30.0,
    posts_last_30d: int = 0,
) -> ViewsForecast:
    """Rough first-week views range for a short. A heuristic, not a promise.

    Platforms do not publish their ranking formulas and a single video can
    break out or flop for reasons no model sees. This estimates an order of
    magnitude from the account's own history: recent average views matter
    most, then audience size, hook strength, length and posting consistency.
    """
    if avg_views > 0:
        base = avg_views
        basis = f"based on your recent average of {avg_views:.0f} views/video"
    elif followers > 0:
        base = max(50.0, followers * 0.15)
        basis = f"based on {followers} followers (no view history given)"
    else:
        base = 100.0
        basis = "new account with no history: cold-start baseline"

    hook = max(0.0, min(10.0, hook_score))
    hook_factor = 0.5 + hook / 10.0            # 0.5x (weak hook) .. 1.5x (strong)
    if duration_s <= 15:
        length_factor = 1.15                   # very short loops replay well
    elif duration_s <= 45:
        length_factor = 1.0
    elif duration_s <= 90:
        length_factor = 0.85
    else:
        length_factor = 0.65                   # long shorts complete less often
    consistency = 1.0 + min(posts_last_30d, 30) / 100.0   # up to +30%

    median = base * hook_factor * length_factor * consistency
    return ViewsForecast(
        low=max(1, round(median * 0.3)),
        median=max(1, round(median)),
        high=max(1, round(median * 4)),
        basis=basis + "; heuristic range, not a guarantee",
    )
