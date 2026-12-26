"""Diálogo de gestión completa de perfiles acústicos."""

from __future__ import annotations

import json
import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QDoubleSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ...profiles import PROFILE_VERSION, Profile, ProfileManager


class ProfilesDialog(QDialog):
    def __init__(self, ctx, parent=None, manager: ProfileManager | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        if manager is None:
            manager = getattr(ctx, "profiles", None)
        self.manager: ProfileManager = manager if manager is not None else ProfileManager()
        self._editing_id: str | None = None
        self.setWindowTitle("Perfiles acústicos")
        self.resize(1000, 700)

        lay = QVBoxLayout(self)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Buscar por nombre, categoría o etiqueta...")
        lay.addWidget(self.txt_search)

        splitter = QSplitter()
        left = QWidget()
        left_lay = QVBoxLayout(left)
        self.lst = QListWidget()
        self.lst.itemSelectionChanged.connect(self._on_selected)
        left_lay.addWidget(self.lst, 1)

        list_buttons = QHBoxLayout()
        self.btn_new = QPushButton("Nuevo")
        self.btn_duplicate = QPushButton("Duplicar")
        self.btn_delete = QPushButton("Eliminar")
        self.btn_import = QPushButton("Importar")
        self.btn_export = QPushButton("Exportar")
        for button in (
            self.btn_new,
            self.btn_duplicate,
            self.btn_delete,
            self.btn_import,
            self.btn_export,
        ):
            list_buttons.addWidget(button)
        list_buttons.addStretch(1)
        left_lay.addLayout(list_buttons)
        splitter.addWidget(left)

        right = QWidget()
        right_lay = QVBoxLayout(right)
        group = QGroupBox("Datos del perfil")
        form = QFormLayout()
        self.txt_name = QLineEdit()
        self.txt_desc = QLineEdit()
        self.txt_category = QLineEdit()
        self.txt_tags = QLineEdit()
        self.spin_duration = QDoubleSpinBox()
        self.spin_duration.setRange(0.0, 86400.0)
        self.spin_duration.setSingleStep(1.0)
        self.spin_duration.setDecimals(1)
        self.txt_sources = QLineEdit()
        self.txt_sources.setPlaceholderText("white, rain, ocean")
        self.txt_proportions = QLineEdit()
        self.txt_proportions.setPlaceholderText('{"white": 1.0}')
        self.txt_eq = QLineEdit()
        self.txt_eq.setPlaceholderText('{"1000": 2.0}')
        self.txt_dsp = QPlainTextEdit()
        self.txt_dsp.setPlaceholderText('{"fade_s": 0.05}')
        self.txt_dsp.setFixedHeight(64)
        self.chk_favorite = QCheckBox("Favorito")

        form.addRow("Nombre*", self.txt_name)
        form.addRow("Descripción", self.txt_desc)
        form.addRow("Categoría", self.txt_category)
        form.addRow("Etiquetas (separadas por coma)", self.txt_tags)
        form.addRow("Duración (s)", self.spin_duration)
        form.addRow("Fuentes", self.txt_sources)
        form.addRow("Proporciones (JSON)", self.txt_proportions)
        form.addRow("EQ (JSON)", self.txt_eq)
        form.addRow("DSP (JSON)", self.txt_dsp)
        form.addRow("", self.chk_favorite)
        group.setLayout(form)
        right_lay.addWidget(group)

        actions = QHBoxLayout()
        self.btn_save = QPushButton("Guardar")
        self.btn_apply = QPushButton("Aplicar")
        self.btn_favorite = QPushButton("Favoritar")
        self.btn_validate = QPushButton("Validar")
        for button in (
            self.btn_save,
            self.btn_apply,
            self.btn_favorite,
            self.btn_validate,
        ):
            actions.addWidget(button)
        actions.addStretch(1)
        right_lay.addLayout(actions)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Guardar y cerrar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._save_and_accept)
        buttons.rejected.connect(self.reject)
        right_lay.addWidget(buttons)
        splitter.addWidget(right)
        splitter.setSizes([360, 640])
        lay.addWidget(splitter, 1)

        self.btn_new.clicked.connect(self._new)
        self.btn_duplicate.clicked.connect(self._duplicate)
        self.btn_delete.clicked.connect(self._delete)
        self.btn_import.clicked.connect(self._import)
        self.btn_export.clicked.connect(self._export)
        self.btn_save.clicked.connect(lambda: self._save_current(close=False))
        self.btn_apply.clicked.connect(self._apply_current)
        self.btn_favorite.clicked.connect(self._toggle_favorite)
        self.btn_validate.clicked.connect(self._validate_selected)
        self.txt_search.textChanged.connect(self._refresh)

        self._refresh()
        self._clear_form()

    def _clear_form(self) -> None:
        self._editing_id = None
        self.txt_name.clear()
        self.txt_desc.clear()
        self.txt_category.setText("General")
        self.txt_tags.clear()
        self.spin_duration.setValue(0.0)
        self.txt_sources.setText("white")
        self.txt_proportions.setText('{"white": 1.0}')
        self.txt_eq.setText("{}")
        self.txt_dsp.setPlainText("{}")
        self.chk_favorite.setChecked(False)

    def _load(self, profile: Profile) -> None:
        self._editing_id = profile.id
        self.txt_name.setText(profile.name)
        self.txt_desc.setText(profile.description)
        self.txt_category.setText(profile.category)
        self.txt_tags.setText(", ".join(profile.tags))
        self.spin_duration.setValue(float(profile.duration_s))
        self.txt_sources.setText(", ".join(profile.sources))
        self.txt_proportions.setText(json.dumps(profile.proportions, ensure_ascii=False))
        self.txt_eq.setText(json.dumps(profile.eq, ensure_ascii=False))
        self.txt_dsp.setPlainText(json.dumps(profile.dsp, ensure_ascii=False, indent=2))
        self.chk_favorite.setChecked(profile.favorites)

    def _refresh(self) -> None:
        self.lst.clear()
        query = self.txt_search.text().strip()
        for profile in self.manager.search(query):
            marker = " ★" if profile.favorites else ""
            item = QListWidgetItem(f"{profile.name} · {profile.category}{marker}")
            item.setData(Qt.ItemDataRole.UserRole, profile.id)
            self.lst.addItem(item)
        if self._editing_id:
            for index in range(self.lst.count()):
                item = self.lst.item(index)
                if item.data(Qt.ItemDataRole.UserRole) == self._editing_id:
                    self.lst.setCurrentItem(item)
                    break

    def _selected_id(self) -> str | None:
        item = self.lst.currentItem()
        if item is None:
            return None
        return str(item.data(Qt.ItemDataRole.UserRole))

    def _on_selected(self) -> None:
        profile_id = self._selected_id()
        if profile_id:
            profile = self.manager.get(profile_id)
            if profile is not None:
                self._load(profile)

    def _new(self) -> None:
        self._clear_form()
        self.txt_name.setFocus()

    def _collect(self) -> Profile:
        try:
            sources = [s.strip() for s in self.txt_sources.text().split(",") if s.strip()]
            proportions_raw = json.loads(self.txt_proportions.text() or "{}")
            eq_raw = json.loads(self.txt_eq.text() or "{}")
            dsp_raw = json.loads(self.txt_dsp.toPlainText() or "{}")
            if not isinstance(proportions_raw, dict):
                raise ValueError("proporciones debe ser un objeto JSON")
            if not isinstance(eq_raw, dict):
                raise ValueError("EQ debe ser un objeto JSON")
            if not isinstance(dsp_raw, dict):
                raise ValueError("DSP debe ser un objeto JSON")
            proportions = {str(k): float(v) for k, v in proportions_raw.items()}
            eq = {str(k): float(v) for k, v in eq_raw.items()}
            tags = [t.strip() for t in self.txt_tags.text().split(",") if t.strip()]
            return Profile(
                id=self._editing_id or uuid.uuid4().hex[:12],
                name=self.txt_name.text().strip(),
                description=self.txt_desc.text().strip(),
                sources=sources,
                proportions=proportions,
                dsp=dsp_raw,
                eq=eq,
                duration_s=float(self.spin_duration.value()),
                category=self.txt_category.text().strip() or "General",
                tags=tags,
                favorites=self.chk_favorite.isChecked(),
                version=PROFILE_VERSION,
            )
        except Exception as exc:
            raise ValueError(f"Datos inválidos: {exc}") from exc

    def _persist(self) -> None:
        save = getattr(self.ctx, "save_profiles", None)
        if callable(save):
            try:
                save()
            except Exception as exc:
                QMessageBox.warning(self, "Perfiles", f"No se pudo guardar: {exc}")

    def _save_current(self, close: bool = False) -> Profile | None:
        try:
            draft = self._collect()
        except ValueError as exc:
            QMessageBox.warning(self, "Perfil", str(exc))
            return None
        problems = self.manager.validate(draft)
        if problems:
            QMessageBox.warning(self, "Perfil inválido", "\n".join(problems))
            return None
        if self._editing_id is None:
            self.manager.create(
                name=draft.name,
                description=draft.description,
                sources=draft.sources,
                proportions=draft.proportions,
                dsp=draft.dsp,
                eq=draft.eq,
                duration_s=draft.duration_s,
                category=draft.category,
                tags=draft.tags,
                favorites=draft.favorites,
                profile_id=draft.id,
            )
            profile = self.manager.get(draft.id)
        else:
            self.manager.update(
                self._editing_id,
                name=draft.name,
                description=draft.description,
                sources=draft.sources,
                proportions=draft.proportions,
                dsp=draft.dsp,
                eq=draft.eq,
                duration_s=draft.duration_s,
                category=draft.category,
                tags=draft.tags,
                favorites=draft.favorites,
            )
            profile = self.manager.get(self._editing_id)
        assert profile is not None
        self._editing_id = profile.id
        self._persist()
        self._refresh()
        if close:
            self.accept()
        return profile

    def _save_and_accept(self) -> None:
        if self._save_current(close=True) is None:
            return

    def _apply_current(self) -> None:
        profile = self._save_current(close=False)
        if profile is None:
            return
        apply = getattr(self.ctx, "apply_profile", None)
        if not callable(apply):
            QMessageBox.warning(self, "Perfil", "El contexto no soporta aplicar perfiles.")
            return
        try:
            apply(profile)
        except Exception as exc:
            QMessageBox.critical(self, "No se pudo aplicar", str(exc))
            return
        self.accept()

    def _toggle_favorite(self) -> None:
        profile_id = self._selected_id() or self._editing_id
        if not profile_id:
            QMessageBox.info(self, "Perfiles", "Selecciona un perfil primero.")
            return
        self.manager.toggle_favorite(profile_id)
        self._persist()
        self._refresh()

    def _validate_selected(self) -> None:
        profile_id = self._selected_id() or self._editing_id
        if not profile_id:
            QMessageBox.info(self, "Perfiles", "Selecciona un perfil primero.")
            return
        profile = self.manager.get(profile_id)
        if profile is None:
            return
        problems = self.manager.validate(profile)
        if problems:
            QMessageBox.warning(self, "Perfil inválido", "\n".join(problems))
        else:
            QMessageBox.information(self, "Perfil", "El perfil es válido.")

    def _delete(self) -> None:
        profile_id = self._editing_id or self._selected_id()
        if not profile_id:
            QMessageBox.info(self, "Perfiles", "Selecciona un perfil primero.")
            return
        profile = self.manager.get(profile_id)
        if profile is None:
            return
        if QMessageBox.question(
            self,
            "Eliminar perfil",
            f"¿Eliminar «{profile.name}»?",
        ) != QMessageBox.StandardButton.Yes:
            return
        self.manager.remove(profile_id)
        self._persist()
        self._clear_form()
        self._refresh()

    def _duplicate(self) -> None:
        profile_id = self._selected_id()
        if not profile_id:
            QMessageBox.info(self, "Perfiles", "Selecciona un perfil primero.")
            return
        copy = self.manager.duplicate(profile_id)
        self._persist()
        self._refresh()
        for index in range(self.lst.count()):
            item = self.lst.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == copy.id:
                self.lst.setCurrentItem(item)
                self._load(copy)
                break

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar perfiles", "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            imported = self.manager.import_profiles(data)
        except Exception as exc:
            QMessageBox.warning(self, "Importar perfiles", str(exc))
            return
        self._persist()
        self._refresh()
        QMessageBox.information(self, "Importar perfiles", f"{len(imported)} perfiles importados.")

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar perfiles", "profiles.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            self.manager.save(path)
        except Exception as exc:
            QMessageBox.critical(self, "Exportar perfiles", str(exc))
            return
        QMessageBox.information(self, "Exportar perfiles", f"Perfiles exportados a {path}")