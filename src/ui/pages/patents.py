"""Sección de patentes: lista y visor integrado de documentos de docs/patents."""

from __future__ import annotations

import pathlib

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..i18n import translator_for

try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView

    _HAS_PDF = True
except Exception:  # pragma: no cover - depende de la instalación de QtPdf
    QPdfDocument = None
    QPdfView = None
    _HAS_PDF = False

ROOT = pathlib.Path(__file__).resolve().parents[3]
PATENTS_DIR = ROOT / "docs" / "patents"
SUPPORTED_SUFFIXES = {".pdf", ".md", ".txt"}


class PatentsPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.tr = translator_for(ctx)
        self._pdf_doc = None
        self._current_path: pathlib.Path | None = None
        self._current_pages = 0
        self._current_kind = ""
        self._populating = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        title = QLabel("Patentes")
        title.setObjectName("Title")
        lay.addWidget(title)

        desc = QLabel(
            "Documentos de patentes disponibles en docs/patents. "
            "Selecciona un archivo para visualizarlo."
        )
        desc.setWordWrap(True)
        lay.addWidget(desc)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        lay.addWidget(splitter, 1)

        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.setMinimumWidth(230)
        self.list.setAccessibleName("Documentos de patentes")
        left_lay.addWidget(self.list, 1)

        buttons = QHBoxLayout()
        self.btn_open = QPushButton("Abrir externo")
        self.btn_refresh = QPushButton("Actualizar")
        buttons.addWidget(self.btn_open)
        buttons.addWidget(self.btn_refresh)
        buttons.addStretch(1)
        left_lay.addLayout(buttons)
        splitter.addWidget(left)

        self.viewer = QStackedWidget()
        self.lbl_placeholder = QLabel("No hay documentos en docs/patents.")
        self.lbl_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_placeholder.setWordWrap(True)
        self.viewer.addWidget(self.lbl_placeholder)

        self.pdf_view = None
        if _HAS_PDF:
            self.pdf_view = QPdfView()
            try:
                self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
            except Exception:
                pass
            try:
                self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
            except Exception:
                pass
            self.viewer.addWidget(self.pdf_view)

        self.text_view = QTextEdit()
        self.text_view.setReadOnly(True)
        self.viewer.addWidget(self.text_view)
        splitter.addWidget(self.viewer)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([280, 760])

        self.lbl_status = QLabel("")
        self.lbl_status.setWordWrap(True)
        lay.addWidget(self.lbl_status)

        self.list.currentRowChanged.connect(self._load_selected)
        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_open.clicked.connect(self._open_external)
        self.tr.languageChanged.connect(self._update_status)

        self.refresh()

    def _documents(self) -> list[pathlib.Path]:
        if not PATENTS_DIR.exists():
            return []
        docs: list[pathlib.Path] = []
        for p in sorted(PATENTS_DIR.iterdir(), key=lambda x: x.name.lower()):
            if not p.is_file():
                continue
            if p.name.lower() == "readme.md":
                continue
            if p.suffix.lower() in SUPPORTED_SUFFIXES:
                docs.append(p)
        return docs

    def refresh(self) -> None:
        current = self._current_path
        self._populating = True
        self.list.blockSignals(True)
        self.list.clear()
        docs = self._documents()
        for p in docs:
            item = QListWidgetItem(p.name)
            item.setData(Qt.ItemDataRole.UserRole, str(p))
            self.list.addItem(item)
        self.list.blockSignals(False)
        self._populating = False

        if not docs:
            self._current_path = None
            self._current_kind = ""
            self._current_pages = 0
            self._show_placeholder(
                self.tr.t(
                    "No hay documentos en docs/patents.",
                    "No documents in docs/patents.",
                )
            )
            self._update_status()
            self.btn_open.setEnabled(False)
            return

        target_row = 0
        if current is not None:
            for i, p in enumerate(docs):
                if p == current:
                    target_row = i
                    break
        self.list.setCurrentRow(target_row)

    def _load_selected(self, _row: int = -1) -> None:
        if self._populating:
            return
        item = self.list.currentItem()
        if item is None:
            return
        path = pathlib.Path(item.data(Qt.ItemDataRole.UserRole))
        self._current_path = path
        self._current_pages = 0
        self.btn_open.setEnabled(True)
        if not path.exists():
            self._current_kind = "error"
            self._show_placeholder(
                self.tr.t(f"No existe:\n{path}", f"Does not exist:\n{path}")
            )
            self._update_status()
            return
        if path.suffix.lower() == ".pdf":
            self._load_pdf(path)
        else:
            self._load_text(path)

    def _load_pdf(self, path: pathlib.Path) -> None:
        if not _HAS_PDF or self.pdf_view is None:
            self._current_kind = "unavailable"
            self._show_placeholder(
                self.tr.t(
                    "La vista integrada de PDF no está disponible en este sistema. "
                    "Usa «Abrir externo».",
                    'The built-in PDF viewer is not available on this system. '
                    'Use "Open externally".',
                )
            )
            self._update_status()
            return
        try:
            doc = QPdfDocument(self)
            doc.load(str(path))
            pages = int(doc.pageCount())
            if pages <= 0:
                raise RuntimeError(
                    self.tr.t("El PDF no contiene páginas legibles.", "The PDF has no readable pages.")
                )
            self._pdf_doc = doc
            self._current_pages = pages
            self._current_kind = "pdf"
            self.pdf_view.setDocument(doc)
            self.viewer.setCurrentWidget(self.pdf_view)
        except Exception as exc:
            self._pdf_doc = None
            self._current_kind = "error"
            try:
                self.pdf_view.setDocument(None)
            except Exception:
                pass
            self._show_placeholder(
                self.tr.t(f"No se pudo abrir el PDF:\n{exc}", f"Could not open the PDF:\n{exc}")
            )
        self._update_status()

    def _load_text(self, path: pathlib.Path) -> None:
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            self._current_kind = "error"
            self._show_placeholder(
                self.tr.t(f"No se pudo leer el archivo:\n{exc}", f"Could not read the file:\n{exc}")
            )
            self._update_status()
            return
        self._current_kind = "text"
        self.text_view.setPlainText(content)
        self.viewer.setCurrentWidget(self.text_view)
        self._update_status()

    def _show_placeholder(self, message: str) -> None:
        self.lbl_placeholder.setText(message)
        self.viewer.setCurrentWidget(self.lbl_placeholder)

    def _update_status(self, *_args) -> None:
        if self._current_path is None:
            self.lbl_status.setText(
                self.tr.t("Sin documentos.", "No documents.")
            )
            return
        if self._current_kind == "pdf":
            name = self._current_path.name
            n = self._current_pages
            self.lbl_status.setText(
                self.tr.t(f"{name} · {n} página(s)", f"{name} · {n} page(s)")
            )
        elif self._current_kind == "text":
            name = self._current_path.name
            self.lbl_status.setText(
                self.tr.t(f"{name} · archivo de texto", f"{name} · text file")
            )
        else:
            self.lbl_status.setText("")

    def _open_external(self) -> None:
        if self._current_path is None or not self._current_path.exists():
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._current_path)))
