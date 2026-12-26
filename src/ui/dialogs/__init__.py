"""Diálogos V3 (F7)."""

from .derive_dialog import DeriveProfileDialog
from .library_dialog import SoundEditDialog
from .profiles_dialog import ProfilesDialog
from .dialogs import (
    AboutDialog,
    BaseDialog,
    DevicesDialog,
    ExportDialog,
    GraphicsDialog,
    HelpDialog,
    ProfileDialog,
    SafetyDialog,
    SettingsDialog,
    SleepDialog,
)

__all__ = [
    "AboutDialog",
    "BaseDialog",
    "DevicesDialog",
    "ExportDialog",
    "GraphicsDialog",
    "HelpDialog",
    "ProfileDialog",
    "ProfilesDialog",
    "DeriveProfileDialog",
    "SoundEditDialog",
    "SafetyDialog",
    "SettingsDialog",
    "SleepDialog",
]
