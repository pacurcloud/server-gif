"""Widget para renderizar códigos QR de vinculación con WhatsApp usando ``segno``."""

from __future__ import annotations

import io

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget


def render_qr_pixmap(data: str, *, scale: int = 8) -> QPixmap | None:
    """Genera un ``QPixmap`` PNG desde una cadena QR usando ``segno``.

    Devuelve ``None`` si ``segno`` no está instalado o si ``data`` está vacío.
    """
    if not data:
        return None
    try:
        import segno
    except ImportError:
        return None
    buf = io.BytesIO()
    segno.make(data, error="L").save(buf, kind="png", scale=scale, border=2)
    pixmap = QPixmap()
    if not pixmap.loadFromData(buf.getvalue(), "PNG"):
        return None
    return pixmap


class QrWidget(QWidget):
    """Muestra el QR actual o un mensaje de estado cuando no hay QR pendiente."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._title = QLabel("Código QR de WhatsApp")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setStyleSheet("font-weight: bold; font-size: 14px;")

        self._image = QLabel()
        self._image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image.setMinimumSize(240, 240)
        self._image.setStyleSheet(
            "border: 1px solid #444; border-radius: 8px; background: #1e1e1e; color: #bbb; padding: 12px;"
        )

        self._hint = QLabel("Pulsa Iniciar para conectar tu dispositivo.")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint.setWordWrap(True)

        layout.addWidget(self._title)
        layout.addWidget(self._image)
        layout.addWidget(self._hint)
        self.clear_qr("Pulsa Iniciar para conectar tu dispositivo.")

    def set_qr(self, data: str) -> None:
        pixmap = render_qr_pixmap(data)
        if pixmap is not None:
            scaled = pixmap.scaled(
                240, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
            )
            self._image.setPixmap(scaled)
            self._image.setText("")
            self._hint.setText("Escanea este código en WhatsApp → Dispositivos vinculados.")
        else:
            self._image.setPixmap(QPixmap())
            self._image.setText(f"Instala 'segno' para ver el QR gráfico.\n\n{data[:80]}...")
            self._hint.setText("No se pudo dibujar el QR (falta la librería segno).")

    def clear_qr(self, message: str = "") -> None:
        self._image.setPixmap(QPixmap())
        self._image.setText(message or "Sin código QR activo")
        self._hint.setText(message)
