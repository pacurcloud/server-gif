"""Pestaña de ajustes persistentes conectada a ``SettingsStore``."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config import SettingsStore


class SettingsTab(QWidget):
    """Formulario para editar y guardar ``Settings`` en ``settings.json``."""

    def __init__(self, store: SettingsStore, parent: QWidget | None = None):
        super().__init__(parent)
        self._store = store

        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)

        # --- Acceso ---
        access_group = QGroupBox("Acceso y permisos")
        access_form = QFormLayout(access_group)
        self.allow_others = QCheckBox("Permitir que otros contactos usen el bot (#publico)")
        self.groups_enabled = QCheckBox("Responder en grupos (#grupos)")
        self.private_enabled = QCheckBox("Responder en chats privados (#privado)")
        self.rate_limit_full = QCheckBox("Aplicar límites de uso a todos (#limite)")
        self.owners = QLineEdit()
        self.owners.setPlaceholderText("Ej: 5215512345678, 50212345678 (separados por coma)")
        self.allowed_groups = QLineEdit()
        self.allowed_groups.setPlaceholderText("Vacío = todos los grupos; o JIDs separados por coma")

        access_form.addRow(self.allow_others)
        access_form.addRow(self.groups_enabled)
        access_form.addRow(self.private_enabled)
        access_form.addRow(self.rate_limit_full)
        access_form.addRow("Dueños extra:", self.owners)
        access_form.addRow("Grupos permitidos:", self.allowed_groups)
        layout.addWidget(access_group)

        # --- Stickers ---
        sticker_group = QGroupBox("Stickers")
        sticker_form = QFormLayout(sticker_group)
        self.pack_name = QLineEdit()
        self.pack_name.setPlaceholderText("Vacío = nombre por defecto")
        self.pack_author_auto = QCheckBox("Usar el nombre de quien pide el sticker como autor")
        self.pack_author = QLineEdit()
        self.pack_author.setPlaceholderText("Autor fijo (si desactivas la casilla superior)")
        self.owner_sticker_seconds = QSpinBox()
        self.owner_sticker_seconds.setRange(5, 30)
        self.owner_sticker_seconds.setSuffix(" s")
        self.long_for_all = QCheckBox("Permitir duración larga a todos los usuarios")
        self.sound_sticker_native = QCheckBox("Intentar formato nativo experimental para #s+a")

        self.pack_author_auto.toggled.connect(lambda checked: self.pack_author.setEnabled(not checked))

        sticker_form.addRow("Nombre del paquete:", self.pack_name)
        sticker_form.addRow(self.pack_author_auto)
        sticker_form.addRow("Autor del paquete:", self.pack_author)
        sticker_form.addRow("Duración máx. dueño:", self.owner_sticker_seconds)
        sticker_form.addRow(self.long_for_all)
        sticker_form.addRow(self.sound_sticker_native)
        layout.addWidget(sticker_group)

        # --- #m-ga ---
        mga_group = QGroupBox("Comando #m-ga (GIF + Audio)")
        mga_form = QFormLayout(mga_group)
        self.mga_max_seconds = QSpinBox()
        self.mga_max_seconds.setRange(2, 120)
        self.mga_max_seconds.setSuffix(" s")
        self.mga_gif_width = QSpinBox()
        self.mga_gif_width.setRange(120, 1280)
        self.mga_gif_width.setSuffix(" px")
        self.mga_fps = QSpinBox()
        self.mga_fps.setRange(5, 30)
        self.mga_fps.setSuffix(" fps")
        self.mga_audio_voice_note = QCheckBox("Enviar audio como nota de voz")
        self.mga_make_gif_file = QCheckBox("Guardar también archivo .gif real en salida")

        mga_form.addRow("Duración máxima:", self.mga_max_seconds)
        mga_form.addRow("Ancho del GIF:", self.mga_gif_width)
        mga_form.addRow("Cuadros por segundo:", self.mga_fps)
        mga_form.addRow(self.mga_audio_voice_note)
        mga_form.addRow(self.mga_make_gif_file)
        layout.addWidget(mga_group)

        # --- Rendimiento y rutas ---
        sys_group = QGroupBox("Rendimiento y carpetas")
        sys_form = QFormLayout(sys_group)
        self.max_concurrent_jobs = QSpinBox()
        self.max_concurrent_jobs.setRange(1, 8)
        self.max_input_mb = QSpinBox()
        self.max_input_mb.setRange(1, 100)
        self.max_input_mb.setSuffix(" MB")
        self.output_retention_days = QSpinBox()
        self.output_retention_days.setRange(0, 3650)
        self.output_retention_days.setSuffix(" días (0 = nunca)")

        self.output_dir = QLineEdit()
        self.output_dir.setPlaceholderText("Vacío = carpeta por defecto")
        out_row = self._dir_row(self.output_dir, "Elegir carpeta de salida")

        self.ffmpeg_dir = QLineEdit()
        self.ffmpeg_dir.setPlaceholderText("Vacío = buscar en PATH / FFMPEG_PATH")
        ff_row = self._dir_row(self.ffmpeg_dir, "Elegir carpeta de FFmpeg")

        sys_form.addRow("Trabajos simultáneos:", self.max_concurrent_jobs)
        sys_form.addRow("Tamaño máx. de entrada:", self.max_input_mb)
        sys_form.addRow("Retención de archivos:", self.output_retention_days)
        sys_form.addRow("Carpeta de salida:", out_row)
        sys_form.addRow("Carpeta de FFmpeg:", ff_row)
        layout.addWidget(sys_group)

        layout.addStretch(1)
        scroll.setWidget(container)
        outer.addWidget(scroll, 1)

        # Barra inferior
        actions = QHBoxLayout()
        self._status_label = QLabel("")
        self._reload_btn = QPushButton("Recargar")
        self._save_btn = QPushButton("Guardar ajustes")
        actions.addWidget(self._status_label, 1)
        actions.addWidget(self._reload_btn)
        actions.addWidget(self._save_btn)
        outer.addLayout(actions)

        self._reload_btn.clicked.connect(self.load_from_store)
        self._save_btn.clicked.connect(self.save_to_store)
        self.load_from_store()

    def _dir_row(self, line_edit: QLineEdit, title: str) -> QWidget:
        wrapper = QWidget()
        row = QHBoxLayout(wrapper)
        row.setContentsMargins(0, 0, 0, 0)
        btn = QPushButton("Examinar…")
        btn.clicked.connect(lambda: self._pick_dir(line_edit, title))
        row.addWidget(line_edit, 1)
        row.addWidget(btn)
        return wrapper

    def _pick_dir(self, target: QLineEdit, title: str) -> None:
        chosen = QFileDialog.getExistingDirectory(self, title, target.text().strip() or "")
        if chosen:
            target.setText(chosen)

    def load_from_store(self) -> None:
        s = self._store.get()
        self.allow_others.setChecked(s.allow_others)
        self.groups_enabled.setChecked(s.groups_enabled)
        self.private_enabled.setChecked(s.private_enabled)
        self.rate_limit_full.setChecked(s.rate_limit_full)
        self.owners.setText(", ".join(s.owners))
        self.allowed_groups.setText(", ".join(s.allowed_groups))

        self.pack_name.setText(s.pack_name)
        auto_author = s.pack_author is None
        self.pack_author_auto.setChecked(auto_author)
        self.pack_author.setEnabled(not auto_author)
        self.pack_author.setText("" if auto_author else (s.pack_author or ""))
        self.owner_sticker_seconds.setValue(s.owner_sticker_seconds)
        self.long_for_all.setChecked(s.long_for_all)
        self.sound_sticker_native.setChecked(s.sound_sticker_native)

        self.mga_max_seconds.setValue(s.mga_max_seconds)
        self.mga_gif_width.setValue(s.mga_gif_width)
        self.mga_fps.setValue(s.mga_fps)
        self.mga_audio_voice_note.setChecked(s.mga_audio_voice_note)
        self.mga_make_gif_file.setChecked(s.mga_make_gif_file)

        self.max_concurrent_jobs.setValue(s.max_concurrent_jobs)
        self.max_input_mb.setValue(s.max_input_mb)
        self.output_retention_days.setValue(s.output_retention_days)
        self.output_dir.setText(s.output_dir)
        self.ffmpeg_dir.setText(s.ffmpeg_dir)
        self._status_label.setText("")

    def save_to_store(self) -> None:
        owners = [x.strip() for x in self.owners.text().split(",") if x.strip()]
        groups = [x.strip() for x in self.allowed_groups.text().split(",") if x.strip()]
        pack_author = None if self.pack_author_auto.isChecked() else self.pack_author.text().strip()
        try:
            self._store.update(
                allow_others=self.allow_others.isChecked(),
                groups_enabled=self.groups_enabled.isChecked(),
                private_enabled=self.private_enabled.isChecked(),
                rate_limit_full=self.rate_limit_full.isChecked(),
                owners=owners,
                allowed_groups=groups,
                pack_name=self.pack_name.text().strip(),
                pack_author=pack_author,
                owner_sticker_seconds=self.owner_sticker_seconds.value(),
                long_for_all=self.long_for_all.isChecked(),
                sound_sticker_native=self.sound_sticker_native.isChecked(),
                mga_max_seconds=self.mga_max_seconds.value(),
                mga_gif_width=self.mga_gif_width.value(),
                mga_fps=self.mga_fps.value(),
                mga_audio_voice_note=self.mga_audio_voice_note.isChecked(),
                mga_make_gif_file=self.mga_make_gif_file.isChecked(),
                max_concurrent_jobs=self.max_concurrent_jobs.value(),
                max_input_mb=self.max_input_mb.value(),
                output_retention_days=self.output_retention_days.value(),
                output_dir=self.output_dir.text().strip(),
                ffmpeg_dir=self.ffmpeg_dir.text().strip(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Error al guardar", str(exc))
            return
        self.load_from_store()
        self._status_label.setText("Ajustes guardados.")
