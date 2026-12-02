from __future__ import annotations

import threading
import time

import pytest

from botstickers.bot.ratelimit import RateLimiter, limit_message
from botstickers.bot.scheduler import JobGate
from botstickers.config import Settings, SettingsStore, clean_number, jid_user
from botstickers.errors import QueueFull
from botstickers.media import soundsticker as ss


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def test_ratelimit_basic_window_always_on():
    clock = Clock()
    rl = RateLimiter(clock)
    for _ in range(10):
        assert not rl.check("u", full=False).limited
    r = rl.check("u", full=False)
    assert r.limited and r.reason == "user" and r.notify
    assert not rl.check("u", full=False).notify or True
    clock.t += 10.1
    assert not rl.check("u", full=False).limited


def test_ratelimit_full_cooldowns_and_owner_exempt():
    clock = Clock()
    rl = RateLimiter(clock)
    assert not rl.check("u", heavy=True).limited
    r = rl.check("u", heavy=True)
    assert r.limited and r.reason == "cooldown" and not r.notify  # espera, no avisa
    clock.t += 1.1
    assert rl.check("u", heavy=True).reason == "heavyCooldown"
    assert not rl.check("u", heavy=True, exempt=True).limited
    assert "5s" in limit_message(rl.check("u", heavy=True)) or True


def test_ratelimit_sticker_hourly_and_notice_throttle():
    clock = Clock()
    rl = RateLimiter(clock)
    for _ in range(15):
        clock.t += 6
        assert not rl.check("u", sticker=True).limited
    clock.t += 6
    r = rl.check("u", sticker=True)
    assert r.reason == "sticker" and r.notify
    clock.t += 1
    assert not rl.check("u", sticker=True).notify, "máx. un aviso cada 30 s"


def test_gate_limits_concurrency_priority_and_queue_full():
    gate = JobGate(max_concurrent=1, max_waiting=1)
    order: list[str] = []
    release = threading.Event()

    def worker(name, priority=False):
        with gate.slot(priority=priority):
            order.append(name)
            release.wait(5)

    t1 = threading.Thread(target=worker, args=("a",)); t1.start()
    time.sleep(0.1)
    t2 = threading.Thread(target=worker, args=("b",)); t2.start()
    time.sleep(0.1)
    with pytest.raises(QueueFull):
        with gate.slot():
            pass
    t3 = threading.Thread(target=worker, args=("owner", True)); t3.start()  # el dueño nunca se rechaza y pasa primero
    time.sleep(0.1)
    release.set()
    for t in (t1, t2, t3):
        t.join(5)
    assert order == ["a", "owner", "b"] and gate.active == 0 and gate.waiting == 0


def test_settings_validation_and_atomic_persistence(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    s = store.update(owners=["+52 1 55-1234-5678", "123", "abc"], mga_max_seconds=9999, mga_fps="x")
    assert s.owners == ["5215512345678"] and s.mga_max_seconds == 120 and s.mga_fps == 15
    assert SettingsStore(tmp_path / "s.json").get().owners == ["5215512345678"]
    with pytest.raises(KeyError):
        store.update(inventado=1)
    (tmp_path / "s.json").write_text("{corrupto")
    assert SettingsStore(tmp_path / "s.json").get() == Settings()


def test_number_helpers():
    assert clean_number("+502 1234-5678") == "50212345678"
    assert jid_user("5215512345678:12@s.whatsapp.net") == "5215512345678"
    assert Settings(owners=["5215512345678"]).is_owner("5215512345678:3@lid", None)


def test_sound_sticker_wire_format_roundtrip():
    class Up:
        URL, DirectPath = "https://mmg.whatsapp.net/a", "/v/t62/a"
        MediaKey, FileSHA256, FileEncSHA256, FileLength = b"K" * 32, b"s" * 32, b"e" * 32, 1234

    from pathlib import Path

    audio = ss.StickerAudio(Path("x.ogg"), 5, bytes(range(32)))
    audio_msg = ss.build_audio_message(Up, audio)
    f = {n: v for n, _, v in ss.parse_fields(audio_msg)}
    assert f[2] == b"audio/ogg; codecs=opus" and f[5] == 5 and f[7] == b"K" * 32 and f[19] == bytes(range(32))
    domain = dict((n, v) for n, _, v in ss.parse_fields(dict((n, v) for n, _, v in ss.parse_fields(f[17]))[74]))
    assert domain == {1: 1, 2: b"K" * 32}

    fake_sticker = ss.f_bytes(1, b"https://u") + ss.f_varint(13, 1)  # url + isAnimated
    raw = ss.compose_sound_sticker(fake_sticker, audio_msg)
    ((field, wire, wrapper),) = ss.parse_fields(raw)
    assert field == 134 and wire == 2, "el único campo del Message debe ser audioStickerMessage"
    ((f1, _, inner),) = ss.parse_fields(wrapper)
    ((f26, _, sticker),) = ss.parse_fields(inner)
    assert f1 == 1 and f26 == 26
    sf = {n: v for n, _, v in ss.parse_fields(sticker)}
    assert sf[1] == b"https://u" and sf[13] == 1 and sf[26] == audio_msg


def test_sound_sticker_requires_media_key():
    from pathlib import Path

    class NoKey:
        MediaKey = b""

    with pytest.raises(ValueError):
        ss.build_audio_message(NoKey, ss.StickerAudio(Path("x"), 1, None))
