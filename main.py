"""Punto de entrada de BotStickers (GUI PyQt6 por defecto, --headless con QR en terminal, --demo)."""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
from logging.handlers import RotatingFileHandler
from typing import Sequence

from botstickers.bot.service import BotService, default_backend_factory
from botstickers.config import Paths
from botstickers.errors import BotError
from botstickers.events import EventHub, Status
from botstickers.media.fast_core import HAS_RUST_CORE


def _configure_logging(paths: Paths, level_name: str) -> None:
    paths.ensure()
    level = getattr(logging, level_name.upper(), logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")

    root = logging.getLogger("botstickers")
    root.setLevel(level)
    if not root.handlers:
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        root.addHandler(console)

        file_handler = RotatingFileHandler(
            paths.logs_dir / "botstickers.log", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)


def print_qr_terminal(qr_data: str) -> None:
    """Imprime el QR en consola usando 'segno' si está disponible, o texto plano."""
    print("\nEscanea este QR en WhatsApp → Dispositivos vinculados:\n")
    try:
        import segno  # type: ignore

        segno.make(qr_data, error="L").terminal(compact=True)
    except ImportError:
        print("[QR] Instala 'segno' para verlo dibujado en terminal:")
        print(qr_data)
    print()


async def run_headless(service: BotService, *, demo: bool) -> int:
    """Ejecuta el servicio en consola conectado a EventHub y cierra limpio con Ctrl+C / SIGTERM."""
    log = logging.getLogger("botstickers.cli")
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except (NotImplementedError, RuntimeError):
            # En Windows el loop puede no soportar add_signal_handler
            signal.signal(sig, lambda *_args: loop.call_soon_threadsafe(stop_event.set))

    service.hub.subscribe("status", lambda st: log.info("Estado: %s", Status.LABELS.get(st, st)))
    service.hub.subscribe("qr", print_qr_terminal)

    log.info("Iniciando en modo --headless (demo=%s, rust_core=%s)", demo, HAS_RUST_CORE)
    try:
        service.start()
    except BotError as exc:
        log.error("%s", exc.user_message)
        return 1

    log.info("Bot en ejecución en consola. Presiona Ctrl+C para detener.")
    try:
        await stop_event.wait()
    finally:
        log.info("Cerrando BotService limpiamente…")
        service.stop()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="botstickers", description="BotStickers CLI / GUI")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Ejecuta en modo consola sin interfaz PyQt6 (muestra QR en terminal).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Usa FakeBackend de prueba sin conectar a WhatsApp real.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Nivel de registro (por defecto: INFO).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = Paths()
    _configure_logging(paths, args.log_level)

    if args.demo:
        from botstickers.bot.fake_backend import FakeBackend

        def factory(hub: EventHub, _paths: Paths) -> FakeBackend:
            return FakeBackend(hub, connect_delay=2.0)
    else:
        factory = default_backend_factory

    service = BotService(paths=paths, backend_factory=factory)

    if args.headless:
        try:
            return asyncio.run(run_headless(service, demo=args.demo))
        except KeyboardInterrupt:
            logging.getLogger("botstickers.cli").info("Interrumpido por el usuario.")
            service.stop()
            return 0

    from botstickers.gui import run_gui

    logging.getLogger("botstickers.cli").info("Iniciando GUI PyQt6 (demo=%s, rust_core=%s)", args.demo, HAS_RUST_CORE)
    return run_gui(service, demo=args.demo)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
