from __future__ import annotations

import pytest

from botstickers.errors import UserError
from botstickers.media.ffmpeg import probe
from botstickers.media.gifaudio import GifAudioOptions, process_video

from .conftest import needs_ffmpeg

pytestmark = needs_ffmpeg


def test_pack_with_audio(tools, video_with_audio, tmp_path):
    res = process_video(tools, video_with_audio, tmp_path, GifAudioOptions(max_seconds=2, width=320))

    assert res.gif and res.gif.read_bytes()[:4] == b"GIF8"
    assert res.audio and res.audio.read_bytes()[:4] == b"OggS"

    sound, loop = probe(tools, res.sound_video), probe(tools, res.loop_video)
    assert sound.has_audio and sound.vcodec == "h264" and sound.acodec == "aac"
    assert not loop.has_audio, "el MP4 en bucle (gifPlayback) no debe llevar audio"
    assert loop.width <= 320 and loop.width % 2 == 0 and loop.height % 2 == 0
    assert 1.5 <= sound.duration <= 2.5, "debe recortar a max_seconds"
    assert all(p.parent == res.folder for p in res.files)


def test_video_without_audio_has_no_audio_file(tools, video_silent, tmp_path):
    res = process_video(tools, video_silent, tmp_path, GifAudioOptions(max_seconds=5))
    assert res.audio is None
    assert not probe(tools, res.sound_video).has_audio
    assert res.gif is not None


def test_gif_can_be_disabled(tools, video_with_audio, tmp_path):
    res = process_video(tools, video_with_audio, tmp_path, GifAudioOptions(make_gif=False))
    assert res.gif is None and not list(res.folder.glob("*.gif"))


def test_small_video_is_not_upscaled(tools, video_with_audio, tmp_path):
    res = process_video(tools, video_with_audio, tmp_path, GifAudioOptions(width=1280))
    assert probe(tools, res.loop_video).width == 640


def test_not_a_video_is_rejected_and_leaves_no_folder(tools, tmp_path):
    fake = tmp_path / "x.mp4"
    fake.write_bytes(b"esto no es un video")
    with pytest.raises(Exception):
        process_video(tools, fake, tmp_path / "out", GifAudioOptions())
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())


def test_audio_only_file_is_rejected(tools, tmp_path):
    import subprocess

    wav = tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=duration=1", str(wav)], check=True)
    with pytest.raises(UserError):
        process_video(tools, wav, tmp_path / "out", GifAudioOptions())
