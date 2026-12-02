from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from botstickers.media.ffmpeg import Tools

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="requiere ffmpeg y ffprobe"
)


def _make_video(path: Path, *, audio: bool, seconds: int = 3) -> Path:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=640x360:rate=25"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, check=True)
    return path


@pytest.fixture(scope="session")
def tools() -> Tools:
    return Tools.locate()


@pytest.fixture(scope="session")
def video_with_audio(tmp_path_factory) -> Path:
    return _make_video(tmp_path_factory.mktemp("media") / "con_audio.mp4", audio=True)


@pytest.fixture(scope="session")
def video_silent(tmp_path_factory) -> Path:
    return _make_video(tmp_path_factory.mktemp("media") / "sin_audio.mp4", audio=False)
