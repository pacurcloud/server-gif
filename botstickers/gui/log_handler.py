"""Puente thread-safe entre ``logging`` de Python y señales Qt."""

from __future__ import annotations

import logging
from PyQt6.QtCore import QObject, pyqtSignal


class _LogEmitter(QObject):
    message = pyqtSignal(str)


class QtLogHandler(logging.Handler):
    """Handler de ``logging`` que reenvía cada línea formateada mediante una señal Qt."""

    def __init__(self, parent: QObject | None = None):
        super().__init__()
        self._emitter = _LogEmitter(parent)
        self.message = self._emitter.message
        self.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = self.format(record)
            self._emitter.message.emit(text)
        except RuntimeError:
            # El QObject ya fue destruido al cerrar la aplicación.
            pass
        except Exception:
            self.handleError(record)
