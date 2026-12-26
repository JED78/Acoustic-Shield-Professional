"""Diálogos de biblioteca de sonidos (T05): edición de metadatos."""

from __future__ import annotations

import pathlib

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)

from ...ui.i18n import translator_for


class SoundEditDialog(QDialog):
    """Edición de metadatos de un SoundItem."""

    def __init__(self, ctx, item, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.item = item
        self.tr = translator_for(ctx)
        self.setWindowTitle(self.tr.t("Metadatos del sonido", "Sound metadata"))
        self.resize(560, 420)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        lay.addLayout(form)

        self.txt_name = QLineEdit(item.name)
        self.txt_name.setAccessibleName("Nombre del sonido")
        form.addRow(self.tr.t("Nombre del sonido", "Sound name"), self.txt_name)

        self.txt_desc = QLineEdit(item.description)
        self.txt_desc.setAccessibleName("Descripción del sonido")
        form.addRow(self.tr.t("Descripción del sonido", "Sound description"), self.txt_desc)

        self.txt_tags = QLineEdit(", ".join(item.tags))
        self.txt_tags.setAccessibleName("Etiquetas del sonido")
        form.addRow(self.tr.t("Etiquetas del sonido", "Sound tags"), self.txt_tags)

        self.cmb_category = QComboBox()
        self.cmb_category.setAccessibleName("Categoría del sonido")
        form.addRow(self.tr.t("Categoría del sonido", "Sound category"), self.cmb_category)

        self.txt_source = QLineEdit(item.source_id)
        self.txt_source.setAccessibleName("Fuente del sonido")
        form.addRow(self.tr.t("Fuente del sonido", "Sound source"), self.txt_source)

        self.spin_duration = QSpinBox()
        self.spin_duration.setRange(0, 86400)
        self.spin_duration.setValue(int(item.duration_s or 0))
        self.spin_duration.setAccessibleName("Duración del sonido")
        form.addRow(self.tr.t("Duración del sonido", "Sound duration"), self.spin_duration)

        self.txt_license = QLineEdit(item.license)
        self.txt_license.setAccessibleName("Licencia del sonido")
        form.addRow("Licencia", self.txt_license)

        self.txt_license_url = QLineEdit(item.license_url)
        self.txt_license_url.setAccessibleName("URL de licencia")
        form.addRow(self.tr.t("URL de licencia", "License URL"), self.txt_license_url)

        self.txt_path = QLineEdit(item.path)
        self.txt_path.setReadOnly(True)
        self.txt_path.setAccessibleName("Ruta del archivo")
        form.addRow(self.tr.t("Ruta del archivo", "File path"), self.txt_path)

        self.lbl_hash = QLabel(item.file_hash or "—")
        self.lbl_hash.setAccessibleName("Hash del archivo")
        form.addRow(self.tr.t("Hash del archivo", "File hash"), self.lbl_hash)

        self.chk_preview = QCheckBox(self.tr.t("Vista previa", "Preview"))
        self.chk_preview.setChecked(bool(item.preview))
        form.addRow(self.chk_preview)

        self.chk_favorite = QCheckBox(self.tr.t("Favorito", "Favorite"))
        self.chk_favorite.setChecked(bool(item.favorites))
        form.addRow(self.chk_favorite)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

        self._fill_categories()

    def _fill_categories(self) -> None:
        self.cmb_category.clear()
        library = getattr(self.ctx, "library", None)
        if library is None:
            return
        for cat in library.categories():
            self.cmb_category.addItem(cat.name, cat.id)
        idx = self.cmb_category.findData(self.item.category_id)
        if idx >= 0:
            self.cmb_category.setCurrentIndex(idx)

    def _save(self) -> None:
        library = getattr(self.ctx, "library", None)
        if library is None:
            QMessageBox.warning(self, "Biblioteca", "No hay gestor de biblioteca disponible.")
            return
        category_id = self.cmb_category.currentData()
        if category_id not in {c.id for c in library.categories()}:
            QMessageBox.warning(self, "Categoría inválida", "Selecciona una categoría válida.")
            return
        tags = [t.strip() for t in self.txt_tags.text().split(",") if t.strip()]
        try:
            library.update_item(
                self.item.id,
                name=self.txt_name.text().strip() or self.item.name,
                category_id=category_id,
                description=self.txt_desc.text(),
                source_id=self.txt_source.text().strip(),
                duration_s=float(self.spin_duration.value()),
                tags=tags,
                license=self.txt_license.text(),
                license_url=self.txt_license_url.text(),
                preview=self.chk_preview.isChecked(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Guardar metadatos", f"No se pudo guardar:\n{exc}")
            return
        if self.chk_favorite.isChecked() != bool(self.item.favorites):
            try:
                library.set_favorite(self.item.id, self.chk_favorite.isChecked())
            except Exception:
                pass
        save = getattr(library, "save", None)
        if callable(save):
            try:
                save(str(pathlib.Path("data") / "sound_library.json"))
            except Exception:
                pass
        self.accept()
