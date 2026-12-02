from __future__ import annotations

import io
import subprocess

import pytest
from PIL import Image

from botstickers.errors import UserError
from botstickers.media import square, sticker_tools, stickers
from botstickers.media.ffmpeg import probe
from botstickers.media.webp_exif import WebPError, build_exif, read_pack_info, set_exif

from .conftest import needs_ffmpeg


def _webp(animated: bool, lossless: bool = False) -> bytes:
    buf = io.BytesIO()
    frames = [Image.new("RGBA", (64, 48), c) for c in ((255, 0, 0, 255), (0, 255, 0, 128), (0, 0, 255, 255))]
    if animated:
        frames[0].save(buf, "WEBP", save_all=True, append_images=frames[1:], duration=100, loop=0)
    else:
        frames[0].save(buf, "WEBP", lossless=lossless)
    return buf.getvalue()


@pytest.mark.parametrize("animated,lossless", [(False, False), (False, True), (True, False)])
def test_exif_roundtrip_keeps_image_decodable(animated, lossless):
    original = _webp(animated, lossless)
    out = set_exif(original, build_exif("Mi paquete", "Ana ñandú"))
    info = read_pack_info(out)
    assert info["sticker-pack-name"] == "Mi paquete" and info["sticker-pack-publisher"] == "Ana ñandú"
    img = Image.open(io.BytesIO(out))
    assert img.size == (64, 48) and getattr(img, "n_frames", 1) == (3 if animated else 1)
    assert img.info.get("exif"), "Pillow debe ver el chunk EXIF"


def test_exif_replacement_does_not_duplicate_chunks():
    once = set_exif(_webp(True), build_exif("A", "x"))
    twice = set_exif(once, build_exif("B", "y"))
    assert twice.count(b"EXIF") == 1 and read_pack_info(twice)["sticker-pack-name"] == "B"
    assert int.from_bytes(twice[4:8], "little") == len(twice) - 8, "tamaño RIFF coherente"


def test_exif_rejects_non_webp():
    with pytest.raises(WebPError):
        set_exif(b"no soy un webp", build_exif("A", "b"))


@needs_ffmpeg
def test_static_sticker(tools, tmp_path):
    src = tmp_path / "in.png"
    Image.new("RGB", (800, 300), (200, 30, 30)).save(src)
    data = stickers.make_sticker(tools, src, tmp_path, is_video=False, max_seconds=12, pack_name="P", author="A")
    img = Image.open(io.BytesIO(data))
    assert img.size == (512, 512) and read_pack_info(data)["sticker-pack-publisher"] == "A"
    assert len(data) <= stickers.TARGET_STATIC


@needs_ffmpeg
@pytest.mark.skipif(stickers.FONT_FILE is None, reason="sin fuente para drawtext")
def test_sticker_with_hostile_text_does_not_break_filter(tools, tmp_path):
    src = tmp_path / "in.png"
    Image.new("RGB", (100, 100), (0, 0, 255)).save(src)
    text = "it's: [100%] \\ ; , 'x' $(touch pwned)"
    data = stickers.make_sticker(tools, src, tmp_path, is_video=False, max_seconds=12, overlay_text=text)
    assert Image.open(io.BytesIO(data)).size == (512, 512)
    assert not (tmp_path / "pwned").exists()


@needs_ffmpeg
def test_animated_sticker_fits_limit_and_tomp4_roundtrip(tools, video_with_audio, tmp_path):
    data = stickers.make_sticker(tools, video_with_audio, tmp_path, is_video=True, max_seconds=3)
    assert len(data) <= stickers.TARGET_ANIMATED
    assert sticker_tools.is_animated(data)

    mp4 = sticker_tools.animated_sticker_to_mp4(tools, data, tmp_path / "back.mp4")
    info = probe(tools, mp4)
    assert info.has_video and not info.has_audio and info.width % 2 == 0 and info.duration > 1

    assert sticker_tools.sticker_to_png(data)[:8] == b"\x89PNG\r\n\x1a\n"


@needs_ffmpeg
def test_tomp4_static_sticker_and_garbage(tools, tmp_path):
    mp4 = sticker_tools.animated_sticker_to_mp4(tools, _webp(False), tmp_path / "s.mp4")
    assert 0.8 < probe(tools, mp4).duration < 1.5
    with pytest.raises(UserError):
        sticker_tools.sticker_to_png(b"basura")


@needs_ffmpeg
@pytest.mark.parametrize("mode", ["recorte", "barras", "blur"])
def test_square_modes(tools, video_with_audio, tmp_path, mode):
    side = square.to_square(tools, video_with_audio, tmp_path / f"{mode}.mp4", mode, hq=False)
    info = probe(tools, tmp_path / f"{mode}.mp4")
    assert info.width == info.height == side and info.has_audio


def test_square_mode_parsing():
    assert square.parse_mode(None) == "recorte" and square.parse_mode("BLUR") == "blur"
    assert square.parse_mode("xyz") is None
