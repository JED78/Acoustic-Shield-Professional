"""Diálogo para derivar un perfil a partir de un archivo de audio."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...audio_analyzer import derive_profile_from_file, validate_derived_profile
from ...profiles import PROFILE_VERSION, Profile, ProfileManager


class DeriveProfileDialog(QDialog):
    def __init__(self, ctx, parent, path: str) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.path = str(path)
        manager = getattr(ctx, "profiles", None)
        self.manager: ProfileManager = manager if manager is not None else ProfileManager()
        self.setWindowTitle("Derivar perfil desde audio")
        self.resize(760, 620)

        try:
            profile = derive_profile_from_file(self.path)
        except Exception as exc:
            QMessageBox.critical(self, "Derivar perfil", f"No se pudo analizar el archivo:\n{exc}")
            self.reject()
            return

        profile.id = uuid.uuid4().hex[:12]
        profile.version = PROFILE_VERSION
        self.profile: Profile | None = profile

        lay = QVBoxLayout(self)
        info = QWidget()
        info_lay = QVBoxLayout(info)
        title = QLineEdit(profile.name)
        title.setAccessibleName("Nombre del perfil derivado")
        self.txt_name = title
        info_lay.addWidget(title)
        summary = QPlainTextEdit()
        summary.setReadOnly(True)
        cutoff = profile.dsp.get("cutoff_hz", "—")
        summary.setPlainText(
            "Vista previa del perfil derivado\n"
            f"Archivo: {Path(self.path).name}\n"
            f"Corte bajo pasa: {cutoff} Hz\n"
            f"Fuentes: {', '.join(profile.sources) or '—'}\n"
            f"Proporciones: {json.dumps(profile.proportions, ensure_ascii=False)}\n"
            f"Duración: {profile.duration_s:.1f} s\n"
            f"EQ: plano (0 dB)\n"
            f"Categoría: {profile.category}\n\n"
            "JSON:\n"
            + json.dumps(profile.to_dict(), ensure_ascii=False, indent=2)
        )
        summary.setReadOnly(True)
        info_lay.addWidget(title)
        info_lay.addWidget(summary, 1)
        lay.addWidget(info)

        buttons = QWidget()
        buttons_lay = QVBoxLayout(buttons)
        row = QWidget()
        row_lay = QVBoxLayout(row)
        self.btn_create = QPushButton("Crear y aplicar")
        self.btn_create_only = QPushButton("Crear")
        self.btn_cancel = QPushButton("Cancelar")
        for b in (self.btn_create, self.btn_create_only, self.btn_cancel):
            row_lay.addWidget(b)
        buttons_lay.addWidget(row)
        lay.addWidget(buttons)

        self.btn_create.clicked.connect(lambda: self._create(apply=True))
        self.btn_create_only.clicked.connect(lambda: self._create(apply=False))
        self.btn_cancel.clicked.connect(self.reject)

    def _create(self, apply: bool) -> None:
        if self.profile is None:
            return
        profile = self.profile
        profile.name = self.txt_name.text().strip() or profile.name
        problems = self.manager.validate(profile)
        problems.extend(validate_derived_profile(profile))
        if problems:
            QMessageBox.warning(self, "Perfil derivado inválido", "\n".join(problems))
            return
        created = self.manager.create(
            name=profile.name,
            description=profile.description,
            sources=profile.sources,
            proportions=profile.proportions,
            dsp=profile.dsp,
            eq=profile.eq,
            duration_s=profile.duration_s,
            category=profile.category,
            tags=profile.tags,
            favorites=profile.favorites,
            profile_id=profile.id,
        )
        save = getattr(self.ctx, "save_profiles", None)
        if callable(save):
            try:
                save()
            except Exception as exc:
                QMessageBox.warning(self, "Guardar perfiles", f"No se pudo guardar: {exc}")
                return
        if apply:
            apply_profile = getattr(self.ctx, "apply_profile", None)
            if not callable(apply_profile):
                QMessageBox.warning(self, "Aplicar perfil", "El contexto no soporta aplicar perfiles.")
                return
            try:
                apply_profile(created)
            except Exception as exc:
                QMessageBox.critical(self, "No se pudo aplicar", str(exc))
                return
        self.accept()