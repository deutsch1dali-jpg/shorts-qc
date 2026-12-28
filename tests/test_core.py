from shorts_qc.core import MediaInfo, check


def good() -> MediaInfo:
    return MediaInfo(
        path="demo.mp4", duration=27.7, width=720, height=1280, fps=30.0,
        has_audio=True, audio_codec="aac", video_codec="h264", size_bytes=2_100_000,
    )


def test_good_video_passes():
    assert check(good()).passed


def test_landscape_fails():
    info = good()
    info.width, info.height = 1920, 1080
    report = check(info)
    assert not report.passed
    assert any(c.name == "vertical" and not c.ok for c in report.checks)


def test_missing_audio_fails_when_required():
    info = good()
    info.has_audio = False
    assert not check(info).passed
    assert check(info, require_audio=False).passed


def test_too_long_fails():
    info = good()
    info.duration = 300
    assert not check(info).passed


def test_size_limit():
    assert check(good(), max_size_mb=5).passed
    assert not check(good(), max_size_mb=1).passed


def test_report_dict_shape():
    data = check(good()).to_dict()
    assert data["passed"] is True
    assert data["width"] == 720
    assert {c["name"] for c in data["checks"]} >= {"vertical", "duration", "fps"}
