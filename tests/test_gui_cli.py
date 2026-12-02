"""Pruebas para la GUI PyQt6 y el punto de entrada main.py (compatibles con unittest y pytest)."""

from __future__ import annotations

import logging
import os
import tempfile
import unittest
from pathlib import Path

from PyQt6.QtWidgets import QApplication

import main as cli_main
from botstickers.bot.fake_backend import FakeBackend
from botstickers.bot.service import BotService
from botstickers.config import Paths
from botstickers.events import Status
from botstickers.gui.main_window import MainWindow


class TestCliAndGui(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls._app = QApplication.instance() or QApplication([])

    def test_cli_parser_flags(self) -> None:
        args = cli_main.build_parser().parse_args(["--headless", "--demo", "--log-level", "DEBUG"])
        self.assertTrue(args.headless)
        self.assertTrue(args.demo)
        self.assertEqual(args.log_level, "DEBUG")

    def test_main_window_lifecycle_settings_and_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = Paths(Path(tmp) / "home")
            service = BotService(paths=paths, backend_factory=lambda hub, _p: FakeBackend(hub))
            win = MainWindow(service, demo=True)
            try:
                # Estado inicial y eventos de estado
                self.assertIn("Desconectado", win._status_badge.text())
                service.hub.emit("status", Status.CONNECTED)
                self._app.processEvents()
                self.assertIn("Conectado", win._status_badge.text())

                # Registro en tiempo real
                logging.getLogger("botstickers.test").info("mensaje de prueba gui")
                self._app.processEvents()
                self.assertIn("mensaje de prueba gui", win._log_view.toPlainText())

                # Archivos generados
                out_dir = paths.output_dir(service.store.get())
                sample = out_dir / "prueba.txt"
                sample.write_text("hola", encoding="utf-8")
                service.hub.emit("file", sample)
                self._app.processEvents()
                self.assertEqual(win._files_tab._list.count(), 1)

                # Ajustes
                win._settings_tab.pack_name.setText("MiPaquete")
                win._settings_tab.allow_others.setChecked(True)
                win._settings_tab.save_to_store()
                saved = service.store.get()
                self.assertEqual(saved.pack_name, "MiPaquete")
                self.assertTrue(saved.allow_others)
            finally:
                win.close()


if __name__ == "__main__":
    unittest.main()
