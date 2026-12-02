"""Pestaña de archivos generados con vista previa (``QMovie`` para GIF/WebP y ``QPixmap`` para imágenes)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QMovie, QPixmap
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..config import Paths, SettingsStore

_ANIMATED_EXTS = {".gif", ".webp"}
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp"}


def _human_size(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


class FilesTab(QWidget):
    """Lista los archivos de la carpeta de salida y permite previsualizarlos."""

    def __init__(self, paths: Paths, store: SettingsStore, parent: QWidget | None = None):
        super().__init__(parent)
        self._paths = paths
        self._store = store
        self._movie: QMovie | None = None

        root = QVBoxLayout(self)

        # Barra superior de acciones
        bar = QHBoxLayout()
        self._dir_label = QLabel()
        self._dir_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._refresh_btn = QPushButton("Actualizar")
        self._open_dir_btn = QPushButton("Abrir carpeta")
        self._open_file_btn = QPushButton("Abrir archivo")
        self._delete_btn = QPushButton("Eliminar")
        self._open_file_btn.setEnabled(False)
        self._delete_btn.setEnabled(False)

        bar.addWidget(self._dir_label, 1)
        bar.addWidget(self._refresh_btn)
        bar.addWidget(self._open_dir_btn)
        bar.addWidget(self._open_file_btn)
        bar.addWidget(self._delete_btn)
        root.addLayout(bar)

        # Panel dividido: lista a la izquierda, vista previa a la derecha
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._list = QListWidget()
        splitter.addWidget(self._list)

        preview_box = QWidget()
        preview_layout = QVBoxLayout(preview_box)
        self._preview = QLabel("Selecciona un archivo para previsualizarlo.")
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setMinimumSize(280, 280)
        self._preview.setWordWrap(True)
        self._preview.setStyleSheet("border: 1px solid #444; border-radius: 6px; background: #181818; color: #bbb;")
        self._meta = QLabel("")
        self._meta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._meta.setWordWrap(True)

        preview_layout.addWidget(self._preview, 1)
        preview_layout.addWidget(self._meta)
        splitter.addWidget(preview_box)
        splitter.setSizes([320, 400])

        root.addWidget(splitter, 1)

        self._refresh_btn.clicked.connect(self.refresh)
        self._open_dir_btn.clicked.connect(self._open_output_dir)
        self._open_file_btn.clicked.connect(self._open_selected_file)
        self._delete_btn.clicked.connect(self._delete_selected)
        self._list.currentItemChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(lambda _item: self._open_selected_file())

        self.refresh()

    def _output_dir(self) -> Path:
        return self._paths.output_dir(self._store.get())

    def refresh(self) -> None:
        out_dir = self._output_dir()
        self._dir_label.setText(f"Carpeta: {out_dir}")
        current_path = self._selected_path()

        self._stop_movie()
        self._list.clear()

        if not out_dir.is_dir():
            self._clear_preview("La carpeta de salida aún no existe.")
            return

        entries = [p for p in out_dir.iterdir() if p.is_file()]
        entries.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        restored_row = -1
        for idx, path in enumerate(entries):
            stat = path.stat()
            when = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            item = QListWidgetItem(f"{path.name}  ({_human_size(stat.st_size)} • {when})")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self._list.addItem(item)
            if current_path and path == current_path:
                restored_row = idx

        if restored_row >= 0:
            self._list.setCurrentRow(restored_row)
        elif entries:
            self._list.setCurrentRow(0)
        else:
            self._clear_preview("No hay archivos generados todavía.")

    def add_generated_file(self, path: Path) -> None:
        """Llamado cuando el núcleo emite el evento ``file``."""
        self.refresh()
        target = str(path)
        for i in range(self._list.count()):
            item = self._list.item(i)
            if item and item.data(Qt.ItemDataRole.UserRole) == target:
                self._list.setCurrentRow(i)
                break

    def _selected_path(self) -> Path | None:
        item = self._list.currentItem()
        if not item:
            return None
        raw = item.data(Qt.ItemDataRole.UserRole)
        return Path(raw) if raw else None

    def _stop_movie(self) -> None:
        if self._movie is not None:
            self._movie.stop()
            self._preview.setMovie(None)
            self._movie.deleteLater()
            self._movie = None

    def _clear_preview(self, text: str) -> None:
        self._stop_movie()
        self._preview.setPixmap(QPixmap())
        self._preview.setText(text)
        self._meta.setText("")
        self._open_file_btn.setEnabled(False)
        self._delete_btn.setEnabled(False)

    def _on_selection_changed(self, current: QListWidgetItem | None, _previous: QListWidgetItem | None) -> None:
        if not current:
            self._clear_preview("Selecciona un archivo para previsualizarlo.")
            return
        path = Path(current.data(Qt.ItemDataRole.UserRole))
        if not path.is_file():
            self._clear_preview("El archivo ya no existe en disco.")
            return

        self._open_file_btn.setEnabled(True)
        self._delete_btn.setEnabled(True)
        stat = path.stat()
        self._meta.setText(f"{path.name} — {_human_size(stat.st_size)}")

        ext = path.suffix.lower()
        self._stop_movie()
        self._preview.setPixmap(QPixmap())

        if ext in _ANIMATED_EXTS:
            movie = QMovie(str(path))
            if movie.isValid():
                movie.setScaledSize(QSize(260, 260))
                self._movie = movie
                self._preview.setText("")
                self._preview.setMovie(movie)
                movie.start()
                return
            movie.deleteLater()

        if ext in _IMAGE_EXTS or ext in _ANIMATED_EXTS:
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    260, 260, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
                self._preview.setText("")
                self._preview.setPixmap(scaled)
                return

        self._preview.setText(f"Archivo {ext or 'binario'}\n\nUsa 'Abrir archivo' para reproducirlo.")

    def _open_output_dir(self) -> None:
        out_dir = self._output_dir()
        out_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(out_dir)))

    def _open_selected_file(self) -> None:
        path = self._selected_path()
        if path and path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _delete_selected(self) -> None:
        path = self._selected_path()
        if not path:
            return
        ans = QMessageBox.question(
            self,
            "Eliminar archivo",
            f"¿Eliminar '{path.name}' de forma permanente?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        self._stop_movie()
        self._preview.setPixmap(QPixmap())
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, "Error", f"No se pudo eliminar el archivo: {exc}")
        self.refresh()
