"""Biblioteca (F6.6): sonidos/perfiles/favoritos sin gráficos permanentes."""

from __future__ import annotations

import pathlib

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..components.widgets import PrimaryButton
from ..dialogs import DeriveProfileDialog, SoundEditDialog
from ..i18n import translator_for


class BibliotecaPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(self.scroll)

        content = QWidget()
        self.scroll.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(12, 12, 12, 12)

        title = QLabel("Biblioteca")
        title.setObjectName("Title")
        lay.addWidget(title)

        bar = QHBoxLayout()
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Buscar sonido o perfil…")
        self.txt_search.setAccessibleName("Buscar en la biblioteca")
        bar.addWidget(self.txt_search, 1)
        self.btn_add = QPushButton("Añadir archivo…")
        bar.addWidget(self.btn_add)
        lay.addLayout(bar)

        self.lst = QListWidget()
        self.lst.setAccessibleName("Elementos de la biblioteca")
        lay.addWidget(self.lst, 1)
        self.lbl_license = QLabel("")
        self.lbl_license.setWordWrap(True)
        lay.addWidget(self.lbl_license)

        actions = QHBoxLayout()
        self.btn_play = PrimaryButton("Reproducir")
        self.btn_fav = QPushButton("Favorito")
        self.btn_edit = QPushButton("Editar metadatos…")
        self.btn_analyze = QPushButton("Analizar")
        self.btn_derive = QPushButton("Derivar perfil…")
        self.btn_export_lib = QPushButton("Exportar biblioteca…")
        self.btn_import_lib = QPushButton("Importar biblioteca…")
        for b in (self.btn_play, self.btn_fav, self.btn_edit, self.btn_analyze, self.btn_derive, self.btn_export_lib, self.btn_import_lib):
            actions.addWidget(b)
        actions.addStretch(1)
        lay.addLayout(actions)

        self.txt_search.textChanged.connect(lambda _t: self.refresh())
        self.btn_play.clicked.connect(self._play_selected)
        self.btn_fav.clicked.connect(self._toggle_fav)
        self.btn_edit.clicked.connect(self._edit_selected)
        self.btn_analyze.clicked.connect(self._analyze_selected)
        self.btn_derive.clicked.connect(self._derive_profile)
        self.btn_add.clicked.connect(self._add_file)
        self.btn_export_lib.clicked.connect(self._export_library)
        self.btn_import_lib.clicked.connect(self._import_library)
        self.lst.itemDoubleClicked.connect(lambda _i: self._play_selected())
        self.lst.currentRowChanged.connect(self._update_license)
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)
        self.refresh()

    # -- datos ------------------------------------------------------------------
    def _entries(self) -> list[tuple[str, str, str, bool]]:
        """(kind, id, label, favorite) desde library + profiles reales."""
        out: list[tuple[str, str, str, bool]] = []
        query = self.txt_search.text().strip().lower()
        try:
            if self.ctx.library is not None:
                for item in self.ctx.library.items():
                    label = f"♪ {item.name} · {item.category_id}"
                    if getattr(item, "license", ""):
                        label += f" · {item.license}"
                    if query and query not in label.lower():
                        continue
                    out.append(("sound", item.id, label, bool(getattr(item, "favorites", False))))
        except Exception:
            pass
        try:
            if self.ctx.profiles is not None:
                for p in self.ctx.profiles.all():
                    label = f"Perfil · {p.name}"
                    if query and query not in label.lower():
                        continue
                    out.append(("profile", p.id, label, bool(getattr(p, "favorites", False))))
        except Exception:
            pass
        return out

    def refresh(self) -> None:
        self.lst.clear()
        for kind, eid, label, fav in self._entries():
            it = QListWidgetItem(("★ " if fav else "") + self.tr.translate(label))
            it.setData(256, (kind, eid))
            self.lst.addItem(it)
        self._update_license(self.lst.currentRow())

    def _update_license(self, row: int) -> None:
        if row < 0 or row >= self.lst.count():
            self.lbl_license.setText("")
            return
        data = self.lst.item(row).data(256)
        if not data:
            self.lbl_license.setText("")
            return
        kind, eid = data
        if kind != "sound" or self.ctx.library is None:
            self.lbl_license.setText(
                self.tr.t("Perfil: sin licencia de sonido.", "Profile: no sound license.")
            )
            return
        try:
            item = self.ctx.library.get_item(eid)
        except Exception:
            self.lbl_license.setText(self.tr.t("Elemento no disponible.", "Item unavailable."))
            return
        license = getattr(item, "license", "") or "Sin declarar"
        url = getattr(item, "license_url", "") or ""
        extra = ""
        path = getattr(item, "path", "")
        if path:
            try:
                from ..audio_analyzer.decoder import load_audio_info

                info = load_audio_info(path)
                seconds = float(info.get("duration", 0.0))
                extra = f" · {int(seconds // 60):02d}:{int(seconds % 60):02d} · {int(info.get('sample_rate', 0))} Hz"
            except Exception:
                extra = " · metadata no disponible"
        self.lbl_license.setText(
            self.tr.translate(f"Licencia: {license}" + (f" · {url}" if url else "") + extra)
        )

    def _selected(self) -> tuple[str, str] | None:
        item = self.lst.currentItem()
        if item is None:
            return None
        data = item.data(256)
        return tuple(data) if data else None

    def _play_selected(self) -> None:
        sel = self._selected()
        if sel is None:
            return
        kind, eid = sel
        try:
            if kind == "profile" and self.ctx.profiles is not None:
                prof = self.ctx.profiles.get(eid)
                if prof is not None:
                    self.ctx.apply_profile(prof)
                    return
            if self.ctx.library is not None:
                item = self.ctx.library.get_item(eid)
                if item is not None and getattr(item, "path", ""):
                    path = getattr(item, "path", "")
                    try:
                        if not pathlib.Path(path).exists():
                            raise FileNotFoundError(f"No existe el archivo: {path}")
                        self.ctx.play_file(path)
                        return
                    except Exception as exc:
                        fallback = getattr(item, "source_id", "") or "white"
                        try:
                            self.ctx.play_generator(fallback)
                            self.lbl_license.setText(
                                self.tr.t(
                                    "Archivo no disponible; usando generador de respaldo "
                                    f"«{fallback}» ({pathlib.Path(path).name}). Detalle: {exc}",
                                    "File unavailable; using backup generator "
                                    f'"{fallback}" ({pathlib.Path(path).name}). Detail: {exc}',
                                )
                            )
                            return
                        except Exception as fallback_exc:
                            QMessageBox.warning(
                                self,
                                self.tr.t("Reproducir", "Play"),
                                self.tr.t(
                                    f"No se pudo reproducir {item.name}:\n{exc}\n"
                                    f"Tampoco el respaldo «{fallback}»:\n{fallback_exc}",
                                    f"Could not play {item.name}:\n{exc}\n"
                                    f'Backup "{fallback}" also failed:\n{fallback_exc}',
                                ),
                            )
                            return
                if item is not None and getattr(item, "source_id", ""):
                    self.ctx.play_generator(item.source_id)
                elif item is not None:
                    QMessageBox.warning(
                        self,
                        self.tr.t("Reproducir", "Play"),
                        self.tr.t(
                            f"{item.name} no tiene archivo local ni generador de respaldo.",
                            f"{item.name} has no local file or backup generator.",
                        ),
                    )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Reproducir", "Play"),
                self.tr.t(
                    f"No se pudo reproducir el elemento:\n{exc}",
                    f"Could not play the item:\n{exc}",
                ),
            )

    def _toggle_fav(self) -> None:
        sel = self._selected()
        if sel is None:
            return
        kind, eid = sel
        try:
            if kind == "profile" and self.ctx.profiles is not None:
                self.ctx.profiles.toggle_favorite(eid)
            elif self.ctx.library is not None:
                self.ctx.library.toggle_favorite(eid)
                try:
                    self.ctx.library.save()
                except Exception:
                    pass
        except Exception:
            pass
        self.refresh()

    def _analyze_selected(self) -> None:
        sel = self._selected()
        if sel is None:
            return
        kind, eid = sel
        path = ""
        try:
            if kind == "sound" and self.ctx.library is not None:
                item = self.ctx.library.get_item(eid)
                path = getattr(item, "path", "") if item is not None else ""
        except Exception:
            path = ""
        if path:
            self.ctx.analyze_file(path)
        else:
            self.ctx.play_selected_for_analysis(kind, eid)
        self.ctx.goto(2)

    def _derive_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr.t("Derivar perfil", "Derive profile"),
            "",
            self.tr.t("Audio (*.wav *.mp3 *.flac *.ogg);;Todos (*)", "Audio (*.wav *.mp3 *.flac *.ogg);;All (*)"),
        )
        if not path:
            return
        DeriveProfileDialog(self, self.ctx, path).exec()
        self.refresh()

    def _add_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr.t("Añadir a la biblioteca", "Add to library"),
            "",
            self.tr.t(
                "Audio (*.wav *.mp3 *.flac *.ogg);;Todos (*)",
                "Audio (*.wav *.mp3 *.flac *.ogg);;All (*)",
            ),
        )
        if not path:
            return
        try:
            if self.ctx.add_library_file(path):
                self.refresh()
            else:
                QMessageBox.warning(
                    self,
                    self.tr.t("Añadir archivo", "Add file"),
                    self.tr.t(
                        "No se pudo añadir el archivo a la biblioteca.",
                        "Could not add the file to the library.",
                    ),
                )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Añadir archivo", "Add file"),
                self.tr.t(
                    f"No se pudo añadir el archivo:\n{exc}",
                    f"Could not add the file:\n{exc}",
                ),
            )

    def _edit_selected(self) -> None:
        sel = self._selected()
        if sel is None:
            QMessageBox.information(
                self,
                self.tr.t("Editar metadatos", "Edit metadata"),
                self.tr.t("Selecciona un sonido primero.", "Select a sound first."),
            )
            return
        kind, eid = sel
        if kind != "sound" or self.ctx.library is None:
            QMessageBox.information(
                self,
                self.tr.t("Editar metadatos", "Edit metadata"),
                self.tr.t("Selecciona un sonido de la biblioteca.", "Select a library sound."),
            )
            return
        item = self.ctx.library.get_item(eid)
        if item is None:
            return
        dlg = SoundEditDialog(self.ctx, item, self)
        if dlg.exec():
            self.refresh()

    def _export_library(self) -> None:
        library = getattr(self.ctx, "library", None)
        if library is None:
            QMessageBox.warning(self, "Biblioteca", "No hay gestor de biblioteca disponible.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("Exportar biblioteca", "Export library"),
            str(pathlib.Path("data") / "sound_library.json"),
            self.tr.t("Biblioteca (*.json);;Todos (*)", "Library (*.json);;All (*)"),
        )
        if not path:
            return
        try:
            library.save(path)
            QMessageBox.information(
                self,
                self.tr.t("Exportar biblioteca", "Export library"),
                self.tr.t("Biblioteca exportada correctamente.", "Library exported successfully."),
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Exportar biblioteca", "Export library"),
                self.tr.t(f"No se pudo exportar:\n{exc}", f"Could not export:\n{exc}"),
            )

    def _import_library(self) -> None:
        library = getattr(self.ctx, "library", None)
        if library is None:
            QMessageBox.warning(self, "Biblioteca", "No hay gestor de biblioteca disponible.")
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr.t("Importar biblioteca", "Import library"),
            "",
            self.tr.t("Biblioteca (*.json);;Todos (*)", "Library (*.json);;All (*)"),
        )
        if not path:
            return
        try:
            import json

            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            library.import_library(data)
            save = getattr(library, "save", None)
            if callable(save):
                save(str(pathlib.Path("data") / "sound_library.json"))
            self.refresh()
            QMessageBox.information(
                self,
                self.tr.t("Importar biblioteca", "Import library"),
                self.tr.t("Biblioteca importada correctamente.", "Library imported successfully."),
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Importar biblioteca", "Import library"),
                self.tr.t(f"No se pudo importar:\n{exc}", f"Could not import:\n{exc}"),
            )
