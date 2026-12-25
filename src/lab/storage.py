"""Almacenamiento y exportación de registros de pruebas A/B."""

from __future__ import annotations

import csv
import json
from typing import Any

from .ab_test import TrialRecord

FIELDS = [
    "timestamp",
    "trial",
    "sound_type",
    "config",
    "duration_s",
    "annoyance_before",
    "annoyance_after",
    "comfort",
    "observations",
]


def export_csv(records: list[TrialRecord], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for rec in records:
            row = rec.to_dict()
            writer.writerow({k: row.get(k, "") for k in FIELDS})


def export_json(records: list[TrialRecord], path: str) -> None:
    payload = [rec.to_dict() for rec in records]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def load_records(path: str) -> list[TrialRecord]:
    """Carga registros desde JSON (por defecto) o CSV."""

    if path.lower().endswith(".csv"):
        records: list[TrialRecord] = []
        with open(path, newline="", encoding="utf-8") as fh:

            def _safe_float(val: Any, default: float = 0.0) -> float:
                try:
                    return float(val)
                except (TypeError, ValueError):
                    return default

            for row in csv.DictReader(fh):
                records.append(
                    TrialRecord(
                        timestamp=row.get("timestamp", ""),
                        trial=row.get("trial", ""),
                        sound_type=row.get("sound_type", ""),
                        config=row.get("config", ""),
                        duration_s=_safe_float(row.get("duration_s")),
                        annoyance_before=_safe_float(row.get("annoyance_before")),
                        annoyance_after=_safe_float(row.get("annoyance_after")),
                        comfort=_safe_float(row.get("comfort")),
                        observations=row.get("observations") or "",
                    )
                )
        return records

    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("records", data.get("trials", []))
    return [TrialRecord.from_dict(d) for d in data]


def records_to_dicts(records: list[TrialRecord]) -> list[dict[str, Any]]:
    return [rec.to_dict() for rec in records]
