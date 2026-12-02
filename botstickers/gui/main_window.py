"""Ventana principal PyQt6 de BotStickers."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QFont
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..bot.service import BotService
from ..errors import BotError
from ..events import Status
from .files_tab import FilesTab
from .log_handler import QtLogHandler
from .qr_widget import QrWidget
from .settings_tab import SettingsTab

_STATUS_COLORS = {
    Status.DISCONNECTED: "#888888",
    Status.STARTING: "#d99b26",
    Status.WAITING_QR: "#2b8cbe",
    Status.CONNECTED: "#2e9f5e",
    Status.LOGGED_OUT: "#888888",
    Status.ERROR: "#d64545",
}


class _HubBridge(QObject):
    """Reenvía eventos del ``EventHub`` (hilos secundarios) al hilo principal de Qt."""

    status_changed = pyqtSignal(str)
    qr_received = pyqtSignal(str)
    file_created = pyqtSignal(object)


class MainWindow(QMainWindow):
    """Ventana principal con QR, estado, registro en vivo, archivos y ajustes."""

    def __init__(self, service: BotService, *, demo: bool = False):
        super().__init__()
        self._service = service
        self._demo = demo

        title = "BotStickers (Demo)" if demo else "BotStickers"
        self.setWindowTitle(title)
        self.resize(960, 640)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # --- Barra superior: estado + botones ---
        header = QHBoxLayout()
        self._status_badge = QLabel()
        self._status_badge.setStyleSheet("padding: 4px 10px; border-radius: 10px; font-weight: bold;")
        header.addWidget(self._status_badge)
        if demo:
            demo_lbl = QLabel("MODO DEMO (sin WhatsApp)")
            demo_lbl.setStyleSheet("color: #d99b26; font-weight: bold; margin-left: 8px;")
            header.addWidget(demo_lbl)
        header.addStretch(1)

        self._start_btn = QPushButton("Iniciar")
        self._stop_btn = QPushButton("Detener")
        self._logout_btn = QPushButton("Cerrar sesión")
        self._stop_btn.setEnabled(False)

        header.addWidget(self._start_btn)
        header.addWidget(self._stop_btn)
        header.addWidget(self._logout_btn)
        root.addLayout(header)

        # --- Pestañas ---
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)

        # Pestaña 1: Conexión y registro
        conn_tab = QWidget()
        conn_layout = QVBoxLayout(conn_tab)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._qr = QrWidget()
        splitter.addWidget(self._qr)

        log_box = QWidget()
        log_layout = QVBoxLayout(log_box)
        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("Registro en tiempo real"))
        log_header.addStretch(1)
        clear_log_btn = QPushButton("Limpiar")
        log_header.addWidget(clear_log_btn)
        log_layout.addLayout(log_header)

        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setMaximumBlockCount(2000)
        mono = QFont("Consolas")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        self._log_view.setFont(mono)
        log_layout.addWidget(self._log_view, 1)
        clear_log_btn.clicked.connect(self._log_view.clear)

        splitter.addWidget(log_box)
        splitter.setSizes([320, 600])
        conn_layout.addWidget(splitter, 1)
        self._tabs.addTab(conn_tab, "Conexión")

        # Pestaña 2: Archivos generados
        self._files_tab = FilesTab(service.paths, service.store)
        self._tabs.addTab(self._files_tab, "Archivos")

        # Pestaña 3: Ajustes
        self._settings_tab = SettingsTab(service.store)
        self._tabs.addTab(self._settings_tab, "Ajustes")

        # --- Conexión de señales ---
        self._start_btn.clicked.connect(self._on_start)
        self._stop_btn.clicked.connect(self._on_stop)
        self._logout_btn.clicked.connect(self._on_logout)

        self._bridge = _HubBridge(self)
        self._bridge.status_changed.connect(self._on_status)
        self._bridge.qr_received.connect(self._on_qr)
        self._bridge.file_created.connect(self._on_file)

        service.hub.subscribe("status", self._bridge.status_changed.emit)
        service.hub.subscribe("qr", self._bridge.qr_received.emit)
        service.hub.subscribe("file", self._bridge.file_created.emit)

        self._log_handler = QtLogHandler(self)
        self._log_handler.message.connect(self._append_log)
        self._logger = logging.getLogger("botstickers")
        if self._logger.level == logging.NOTSET:
            self._logger.setLevel(logging.INFO)
        self._logger.addHandler(self._log_handler)

        self._on_status(Status.DISCONNECTED)

    # ------------------------------------------------------------------ acciones
    def _on_start(self) -> None:
        self._start_btn.setEnabled(False)
        try:
            self._service.start()
        except BotError as exc:
            self._start_btn.setEnabled(True)
            QMessageBox.warning(self, "No se pudo iniciar", exc.user_message)
        except Exception as exc:
            self._start_btn.setEnabled(True)
            QMessageBox.critical(self, "Error inesperado", str(exc))

    def _on_stop(self) -> None:
        self._service.stop()

    def _on_logout(self) -> None:
        ans = QMessageBox.question(
            self,
            "Cerrar sesión",
            "¿Desvincular este dispositivo de WhatsApp y borrar la sesión local?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._service.logout()

    # ------------------------------------------------------------------ eventos
    def _on_status(self, status: str) -> None:
        label = Status.LABELS.get(status, status)
        color = _STATUS_COLORS.get(status, "#888888")
        self._status_badge.setText(f"● {label}")
        self._status_badge.setStyleSheet(
            f"padding: 4px 10px; border-radius: 10px; font-weight: bold; "
            f"background: {color}; color: white;"
        )

        active = status in (Status.STARTING, Status.WAITING_QR, Status.CONNECTED)
        self._start_btn.setEnabled(not active)
        self._stop_btn.setEnabled(active)

        if status == Status.CONNECTED:
            self._qr.clear_qr("Conectado a WhatsApp.")
        elif status == Status.DISCONNECTED:
            self._qr.clear_qr("Desconectado. Pulsa Iniciar para conectar.")
        elif status == Status.LOGGED_OUT:
            self._qr.clear_qr("Sesión cerrada. Pulsa Iniciar para vincular de nuevo.")
        elif status == Status.ERROR:
            self._qr.clear_qr("Ocurrió un error. Revisa el registro.")
        elif status == Status.STARTING:
            self._qr.clear_qr("Iniciando conexión…")

    def _on_qr(self, data: str) -> None:
        self._qr.set_qr(data)

    def _on_file(self, path: object) -> None:
        if isinstance(path, Path):
            self._files_tab.add_generated_file(path)
        else:
            self._files_tab.refresh()

    def _append_log(self, line: str) -> None:
        self._log_view.appendPlainText(line)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._logger.removeHandler(self._log_handler)
        if self._service.running:
            self._service.stop()
        super().closeEvent(event)


def run_gui(service: BotService, *, demo: bool = False) -> int:
    """Inicia el bucle gráfico PyQt6 y devuelve el código de salida."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("BotStickers")
    window = MainWindow(service, demo=demo)
    window.show()
    return app.exec()
