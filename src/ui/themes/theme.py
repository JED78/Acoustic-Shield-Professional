"""Tema premium V3 único (DEC-05, F8): tokens §9 literales en QSS nuevo."""

from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

BACKGROUND = "#080B12"
SURFACE = "#101722"
PANEL = "#151D2B"
CYAN = "#00D9FF"
BLUE = "#38BDF8"
VIOLET = "#8B5CF6"
TEXT = "#E2E8F0"
TEXT_DIM = "#94A3B8"
ERROR = "#F87171"
SUCCESS = "#34D399"
BORDER = "#1E2A3D"

TOKENS = {
    "background": BACKGROUND,
    "surface": SURFACE,
    "panel": PANEL,
    "cyan": CYAN,
    "blue": BLUE,
    "violet": VIOLET,
    "text": TEXT,
    "text_dim": TEXT_DIM,
    "error": ERROR,
    "success": SUCCESS,
    "border": BORDER,
}

QSS = f"""
QMainWindow, QWidget {{ background-color: {BACKGROUND}; color: {TEXT}; }}
QWidget#TopBar {{ background-color: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
QWidget#TransportBar {{ background-color: {SURFACE}; border-top: 1px solid {BORDER}; }}
QWidget#NavBar {{ background-color: {SURFACE}; border-right: 1px solid {BORDER}; }}
QWidget#Card {{ background-color: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; }}
QPushButton {{ background-color: {PANEL}; color: {TEXT}; border: 1px solid {BORDER};
  border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {BLUE}; }}
QPushButton:focus {{ border: 2px solid {CYAN}; outline: none; }}
QPushButton:checked {{ background-color: {BLUE}; color: {BACKGROUND}; }}
QPushButton#Primary {{ background-color: {BLUE}; color: {BACKGROUND}; font-weight: 600; }}
QPushButton#Primary:hover {{ background-color: {CYAN}; }}
QPushButton[compact="true"] {{ padding: 4px 10px; border-radius: 6px; font-size: 12px; }}
QPushButton#Danger {{ background-color: transparent; color: {ERROR}; border: 1px solid {ERROR}; font-weight: 700; }}
QPushButton#Danger:hover {{ background-color: {ERROR}; color: {BACKGROUND}; }}
QPushButton#NavButton {{ background: transparent; border: none; border-left: 3px solid transparent;
  text-align: left; padding: 10px 16px; font-size: 13px; color: {TEXT_DIM}; }}
QPushButton#NavButton:hover {{ color: {TEXT}; }}
QPushButton#NavButton:checked {{ color: {CYAN}; border-left: 3px solid {CYAN}; background-color: {PANEL}; }}
QLabel#Title {{ font-size: 16px; font-weight: 700; color: {TEXT}; }}
QLabel#Subtitle {{ font-size: 12px; color: {TEXT_DIM}; }}
QLabel#Dim {{ color: {TEXT_DIM}; font-size: 12px; }}
QLabel#Badge {{ background-color: {PANEL}; border: 1px solid {BORDER}; border-radius: 6px;
  padding: 3px 8px; color: {TEXT_DIM}; font-size: 11px; }}
QSlider::groove:horizontal {{ height: 6px; background: {PANEL}; border-radius: 3px; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -5px 0; border-radius: 8px;
  background: {CYAN}; border: none; }}
QSlider::groove:vertical {{ width: 6px; background: {PANEL}; border-radius: 3px; }}
QSlider::handle:vertical {{ width: 16px; height: 16px; margin: 0 -5px; border-radius: 8px;
  background: {CYAN}; border: none; }}
QComboBox, QLineEdit, QSpinBox, QDoubleSpinBox {{ background-color: {PANEL}; color: {TEXT};
  border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 8px; selection-background-color: {BLUE}; }}
QComboBox:focus, QLineEdit:focus {{ border: 1px solid {CYAN}; }}
QListWidget, QTableWidget {{ background-color: {SURFACE}; border: 1px solid {BORDER};
  border-radius: 8px; color: {TEXT}; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background-color: {PANEL}; color: {CYAN}; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 8px; background-color: {SURFACE}; }}
QTabBar::tab {{ background: transparent; color: {TEXT_DIM}; padding: 8px 16px; }}
QTabBar::tab:selected {{ color: {CYAN}; border-bottom: 2px solid {CYAN}; }}
QDialog {{ background-color: {SURFACE}; }}
QToolTip {{ background-color: {PANEL}; color: {TEXT}; border: 1px solid {BORDER}; }}
QProgressBar {{ background-color: {PANEL}; border: 1px solid {BORDER}; border-radius: 4px;
  text-align: center; color: {TEXT}; }}
QProgressBar::chunk {{ background-color: {CYAN}; border-radius: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {PANEL}; border-radius: 5px; min-height: 30px; }}
"""


QSS_HIGH_CONTRAST = (
    QSS.replace("#080B12", "#000000")
    .replace("#101722", "#050505")
    .replace("#151D2B", "#0A0A0A")
    .replace("#E2E8F0", "#FFFFFF")
    .replace("#94A3B8", "#D1D5DB")
    .replace("#1E2A3D", "#FFFFFF")
)

QSS_LIGHT = (
    QSS.replace("#080B12", "#F3F6FA")
    .replace("#101722", "#FFFFFF")
    .replace("#151D2B", "#E8EEF7")
    .replace("#E2E8F0", "#0F172A")
    .replace("#94A3B8", "#475569")
    .replace("#1E2A3D", "#CBD5E1")
    .replace("#38BDF8", "#0284C7")
    .replace("#00D9FF", "#0369A1")
    .replace("#8B5CF6", "#7C3AED")
    .replace("#F87171", "#B91C1C")
    .replace("#34D399", "#047857")
)


def apply_theme(
    app: QApplication,
    reduce_motion: bool = False,
    high_contrast: bool = False,
    light: bool = False,
) -> None:
    """Aplica QSS V3 (oscuro, claro o alto contraste) y tipografía Inter→Segoe UI."""
    families = {f.lower() for f in QFontDatabase.families()}
    family = (
        "Inter"
        if "inter" in families or any(f.lower().startswith("inter") for f in families)
        else "Segoe UI"
    )
    font = QFont(family, 10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferDefault)
    app.setFont(font)
    stylesheet = QSS_HIGH_CONTRAST if high_contrast else (QSS_LIGHT if light else QSS)
    app.setStyleSheet(stylesheet)
