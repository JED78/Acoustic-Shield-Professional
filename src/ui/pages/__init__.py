"""Páginas V3 (11 secciones; Dashboard por defecto)."""

from .ambient import AmbientPage
from .analizador import AnalizadorPage
from .biblioteca import BibliotecaPage
from .biblioteca_videos import BibliotecaVideosPage
from .dashboard import DashboardPage
from .estudio import EstudioPage
from .laboratorio import LaboratorioPage
from .research import ResearchPage, SafetyPage, SimulatorPage, SourcesPage

__all__ = [
    "AnalizadorPage",
    "AmbientPage",
    "BibliotecaPage",
    "BibliotecaVideosPage",
    "DashboardPage",
    "EstudioPage",
    "LaboratorioPage",
    "ResearchPage",
    "SafetyPage",
    "SimulatorPage",
    "SourcesPage",
]
