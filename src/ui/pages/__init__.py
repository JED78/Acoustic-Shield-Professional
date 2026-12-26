"""Páginas V3 (12 secciones; Dashboard por defecto)."""

from .ambient import AmbientPage
from .analizador import AnalizadorPage
from .biblioteca import BibliotecaPage
from .biblioteca_videos import BibliotecaVideosPage
from .dashboard import DashboardPage
from .estudio import EstudioPage
from .laboratorio import LaboratorioPage
from .patents import PatentsPage
from .research import ResearchPage, SafetyPage, SimulatorPage, SourcesPage

__all__ = [
    "AnalizadorPage",
    "AmbientPage",
    "BibliotecaPage",
    "BibliotecaVideosPage",
    "DashboardPage",
    "EstudioPage",
    "LaboratorioPage",
    "PatentsPage",
    "ResearchPage",
    "SafetyPage",
    "SimulatorPage",
    "SourcesPage",
]
