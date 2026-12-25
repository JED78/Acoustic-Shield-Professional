"""Exportación de informes de investigación y laboratorio (T12.1)."""

from __future__ import annotations

from .builder import build_report, build_report_from_engine
from .exporters import export_csv, export_html, export_json, generate_pdf
from .models import ComfortPoint, Report

REPORT_VERSION = "1.0.0"

__all__ = [
    "Report",
    "ComfortPoint",
    "REPORT_VERSION",
    "build_report",
    "build_report_from_engine",
    "export_csv",
    "export_json",
    "export_html",
    "generate_pdf",
]
