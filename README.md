# shorts-qc

Check a vertical short video **before** you publish it — so TikTok, Instagram
Reels or YouTube Shorts never reject, crop or mute your upload by surprise.

One command tells you if your file is really publish-ready:

```bash
shorts-qc my-video.mp4
```

```
[PASS] my-video.mp4
  ok  vertical: 720x1280
  ok  aspect_9_16: aspect=0.562 (target 0.562)
  ok  resolution: 720x1280 (min 720x1280)
  ok  duration: 27.70s (allowed 3.0-180.0s)
  ok  audio_present: aac
  ok  fps: 30.00 fps (allowed 24-60)
```

## Why

Creators lose reach to boring technical mistakes: a landscape export, a
missing audio track, a 4-minute "Short", a 480p render. `shorts-qc` catches
those in one second, locally, for free — and returns a proper exit code, so
it drops straight into scripts and CI.

## Install

Requires Python 3.10+ and [ffmpeg](https://ffmpeg.org/) (`ffprobe` on PATH).

```bash
pip install shorts-qc
```

From source:

```bash
git clone https://github.com/deutsch1dali-jpg/shorts-qc
cd shorts-qc
pip install .
```

## Usage

```bash
# one video
shorts-qc video.mp4

# a whole batch, fail the script if any file is bad
shorts-qc exports/*.mp4 || echo "fix the export first"

# campaign rules: at least 10 seconds, max 50 MB
shorts-qc --min-duration 10 --max-size-mb 50 clip.mp4

# machine-readable output for your own pipeline
shorts-qc --json video.mp4
```

Exit codes: `0` all checks passed, `1` a check failed, `2` file/probe error.

## Checks

| Check | Rule |
|---|---|
| `vertical` | height > width |
| `aspect_9_16` | aspect ratio within 0.02 of 9:16 |
| `resolution` | at least 720x1280 (configurable) |
| `duration` | 3-180s by default (configurable) |
| `audio_present` | an audio stream exists |
| `fps` | 24-60 fps |
| `file_size` | optional `--max-size-mb` limit |

## Python API

```python
from shorts_qc.core import probe, check

report = check(probe("video.mp4"), min_duration=10)
print(report.passed)
print(report.to_dict())
```

## First-week views estimate

```bash
shorts-qc --predict-views --followers 1200 --avg-views 850 --hook-score 7 video.mp4
# ~  first-week views estimate: 306-4,080 (median ~1,020; based on your recent
#    average of 850 views/video; heuristic range, not a guarantee)
```

A rough range from your own account history (recent average views, followers,
hook strength 0-10, video length, posting consistency). Platforms do not
publish their ranking formulas: treat it as an order of magnitude for planning,
never as a promise.

## Roadmap

- Loudness (LUFS) and silence detection
- Black-frame / frozen-frame detection
- Caption-burn-in and safe-zone overlays
- Per-platform presets (`--preset tiktok|reels|shorts`)

Issues and pull requests are welcome.

## License

MIT
