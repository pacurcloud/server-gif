"""Pruebas de integración: despachador + comandos reales + FakeBackend + ffmpeg real."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from botstickers.bot.dispatcher import Dispatcher
from botstickers.bot.fake_backend import FakeBackend
from botstickers.config import Paths, SettingsStore
from botstickers.events import EventHub
from botstickers.models import IncomingMessage, MediaRef

from .conftest import needs_ffmpeg

pytestmark = needs_ffmpeg


class Env:
    def __init__(self, tmp: Path, tools):
        self.paths = Paths(tmp / "home")
        self.paths.ensure()
        self.hub = EventHub()
        self.files: list[Path] = []
        self.hub.subscribe("file", self.files.append)
        self.store = SettingsStore(self.paths.settings_file)
        self.backend = FakeBackend(self.hub)
        self.dispatcher = Dispatcher(self.backend, self.store, self.paths, tools, self.hub)
        self._n = 0

    def send(self, text="", *, media=None, quoted=None, from_me=True, sender="5215500000001@s.whatsapp.net", group=False):
        self._n += 1
        msg = IncomingMessage(id=f"M{self._n}", chat_id="g@g.us" if group else sender, sender_id=sender,
                              sender_name="Ana", is_group=group, is_from_me=from_me, text=text,
                              timestamp=time.time(), media=media, quoted_media=quoted)
        self.dispatcher.handle(msg)
        return msg

    def wait(self, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            time.sleep(0.2)
            if self.dispatcher.gate.active == 0 and self.dispatcher._pool._work_queue.empty():
                time.sleep(0.3)
                if self.dispatcher.gate.active == 0 and self.dispatcher._pool._work_queue.empty():
                    return
        raise TimeoutError

    def close(self):
        self.dispatcher.shutdown()


@pytest.fixture
def env(tmp_path, tools):
    e = Env(tmp_path, tools)
    yield e
    e.close()


def video(path: Path, mime="video/mp4", seconds=3) -> MediaRef:
    data = path.read_bytes()
    return MediaRef("video", mime, seconds, len(data), loader=lambda: data)


def test_mga_default_sends_gif_loop_then_audio(env, video_with_audio):
    env.send("#m-ga", media=video(video_with_audio))
    env.wait()
    kinds = env.backend.kinds()
    assert kinds.count("video") == 1 and kinds.count("audio") == 1
    vid = next(s for s in env.backend.sent if s[0] == "video")
    aud = next(s for s in env.backend.sent if s[0] == "audio")
    assert vid[3] is True, "debe enviarse con gifPlayback"
    assert aud[2].suffix == ".ogg" and aud[3] is True  # nota de voz por defecto
    assert env.backend.reactions() == ["⏳", "✅"]
    assert {f.suffix for f in env.files} == {".gif", ".mp4", ".ogg"}
    assert all(f.exists() for f in env.files), "los archivos quedan en la carpeta de salida"
    assert not list(env.paths.temp_dir.iterdir()), "los temporales se limpian"


def test_mga_video_mode_keeps_sound_in_one_mp4(env, video_with_audio):
    env.send("#m-ga video", media=video(video_with_audio))
    env.wait()
    assert env.backend.kinds().count("audio") == 0
    vid = next(s for s in env.backend.sent if s[0] == "video")
    assert vid[3] is False and vid[2].name.endswith("_sound.mp4")


def test_mga_gif_mode_has_no_audio_message(env, video_with_audio):
    env.send("#m-ga gif", media=video(video_with_audio))
    env.wait()
    assert env.backend.kinds().count("audio") == 0 and env.backend.kinds().count("video") == 1


def test_mga_on_video_without_audio_explains(env, video_silent):
    env.send("#m-ga", media=video(video_silent))
    env.wait()
    assert "audio" not in env.backend.kinds()
    assert any("no tiene audio" in t for t in env.backend.texts())


def test_mga_replying_to_a_video_works(env, video_with_audio):
    env.send("#m-ga", quoted=video(video_with_audio))
    env.wait()
    assert env.backend.kinds().count("video") == 1


def test_mga_without_video_shows_usage_and_never_loops(env):
    env.send("#m-ga")
    env.wait()
    assert env.backend.reactions() == ["❌"]
    (usage,) = env.backend.texts()
    assert usage.startswith("*[bot]*") and "#m-ga" in usage
    # el texto del bot, devuelto como mensaje entrante, no dispara otro comando
    env.send(usage)
    env.wait()
    assert len(env.backend.texts()) == 1


def test_mga_rejects_oversized_declared_file(env, video_with_audio):
    big = MediaRef("video", "video/mp4", 3, 500 * 1024 * 1024, loader=lambda: b"x")
    env.send("#m-ga", media=big)
    env.wait()
    assert env.backend.reactions()[-1] == "❌" and "Máximo" in env.backend.texts()[0]


def test_mga_rejects_non_video_document(env):
    doc = MediaRef("document", "application/pdf", 0, 10, loader=lambda: b"x")
    env.send("#m-ga", media=doc)
    env.wait()
    assert env.backend.reactions() == ["❌"]


def test_corrupt_video_gives_friendly_error_not_traceback(env):
    bad = MediaRef("video", "video/mp4", 3, 20, loader=lambda: b"no soy un video real")
    env.send("#m-ga", media=bad)
    env.wait()
    assert env.backend.reactions()[-1] == "❌"
    assert all("Traceback" not in t and "ffmpeg" not in t.lower() for t in env.backend.texts())


def test_strangers_are_ignored_by_default_but_can_be_allowed(env, video_with_audio):
    env.send("#m-ga", media=video(video_with_audio), from_me=False, sender="5219999999999@s.whatsapp.net")
    env.wait()
    assert env.backend.sent == []
    env.store.update(allow_others=True)
    env.send("#m-ga", media=video(video_with_audio), from_me=False, sender="5219999999999@s.whatsapp.net")
    env.wait()
    assert env.backend.kinds().count("video") == 1


def test_owner_by_number_and_owner_only_commands(env):
    env.store.update(allow_others=True, owners=["5215512345678"])
    env.send("#limite on", from_me=False, sender="5219999999999@s.whatsapp.net")
    env.wait()
    assert env.backend.sent == [] and not env.store.get().rate_limit_full
    env.send("#limite on", from_me=False, sender="5215512345678:7@s.whatsapp.net")
    env.wait()
    assert env.store.get().rate_limit_full


def test_unknown_text_and_old_messages_are_ignored(env):
    env.send("hola, ¿cómo estás?")
    m = env.send("#ayuda")
    env.wait()
    assert len(env.backend.texts()) == 1
    old = IncomingMessage(id="old", chat_id="x@s.whatsapp.net", sender_id="x@s.whatsapp.net", is_from_me=True,
                          text="#ayuda", timestamp=time.time() - 3600)
    env.dispatcher.handle(old)
    env.wait()
    assert len(env.backend.texts()) == 1
    env.dispatcher.handle(m)  # mismo id: duplicado
    env.wait()
    assert len(env.backend.texts()) == 1


def test_help_lists_mga_and_sound_sticker(env):
    env.send("#ayuda")
    env.wait()
    text = env.backend.texts()[0]
    assert "#m-ga" in text and "#s+a" in text and "#recortar" in text


def test_sticker_command_end_to_end(env, tmp_path):
    from PIL import Image

    p = tmp_path / "a.png"
    Image.new("RGB", (300, 200), (10, 120, 200)).save(p)
    data = p.read_bytes()
    env.send('#s "hola"', media=MediaRef("image", "image/png", 0, len(data), loader=lambda: data))
    env.wait()
    st = next(s for s in env.backend.sent if s[0] == "sticker")
    from botstickers.media.webp_exif import read_pack_info

    assert read_pack_info(st[2].read_bytes())["sticker-pack-publisher"] == "Ana"


def test_paquete_owner_command_changes_pack(env, tmp_path):
    from PIL import Image
    from botstickers.media.webp_exif import read_pack_info

    env.send('#paquete "Mi Pack" "Yo"')
    env.wait()
    p = tmp_path / "a.png"
    Image.new("RGB", (64, 64), (1, 2, 3)).save(p)
    data = p.read_bytes()
    env.send("#s", media=MediaRef("image", "image/png", 0, len(data), loader=lambda: data))
    env.wait()
    info = read_pack_info(next(s for s in env.backend.sent if s[0] == "sticker")[2].read_bytes())
    assert info["sticker-pack-name"] == "Mi Pack" and info["sticker-pack-publisher"] == "Yo"


def test_sound_sticker_native_and_fallback(env, video_with_audio):
    env.send("#s+a", media=video(video_with_audio))
    env.wait()
    assert "sound_sticker" in env.backend.kinds() and "sticker" not in env.backend.kinds()

    env.backend.sent.clear()
    env.backend.supports_sound_sticker = False  # el backend no puede: respaldo
    env.send("#s+a", media=video(video_with_audio))
    env.wait()
    assert env.backend.kinds().count("sticker") == 1 and env.backend.kinds().count("audio") == 1

    env.backend.sent.clear()
    env.backend.supports_sound_sticker = True
    env.store.update(sound_sticker_native=False)  # desactivado en Ajustes
    env.send("#s+a", media=video(video_with_audio))
    env.wait()
    assert "sound_sticker" not in env.backend.kinds() and "sticker" in env.backend.kinds()


def test_sound_sticker_on_silent_video_is_plain_sticker(env, video_silent):
    env.send("#s+a", media=video(video_silent))
    env.wait()
    assert env.backend.kinds().count("sticker") == 1
    assert any("no tiene audio" in t for t in env.backend.texts())


def test_recortar_and_sticker_conversions(env, video_with_audio, tmp_path):
    env.send("#recortar blur", media=video(video_with_audio))
    env.wait()
    assert env.backend.kinds().count("video") == 1
    env.backend.sent.clear()
    env.send("#recortar nada", media=video(video_with_audio))
    env.wait()
    assert env.backend.reactions() == ["❌"]
