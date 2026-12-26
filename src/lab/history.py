"""Historial y analítica entre sesiones (T09).

Unifica sesiones de laboratorio (ResearchEngine), sesiones ambient y preferencias
en un panel de historial con exportación JSON/CSV. Todo se almacena localmente
en `Database` (SQLite) sin telemetría externa.
"""

from __future__ import annotations

import csv
import io
import json
import pathlib
import uuid
from datetime import UTC, datetime
from typing import Any


def _now() -> str:
    return datetime.now(UTC).isoformat()


class HistoryManager:
    """Gestor de historial y analítica entre sesiones."""

    def __init__(self, db, research=None) -> None:
        self.db = db
        self.research = research

    # ------------------------------------------------------------------
    # Registro de sesiones
    # ------------------------------------------------------------------
    def record_session(
        self,
        name: str,
        kind: str = "lab",
        started_at: str | None = None,
        completed_at: str | None = None,
        session_id: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> str:
        sid = session_id or uuid.uuid4().hex[:12]
        if self.db is not None:
            self.db.save_session(
                sid, name, started_at or _now(), completed_at
            )
            if meta:
                self.db.set_config(f"history:meta:{sid}", meta)
        return sid

    def record_result(self, session_id: str, trial: str, field: str, value: float) -> None:
        if self.db is None:
            return
        rid = uuid.uuid4().hex[:12]
        self.db.save_session_result(rid, session_id, trial, field, float(value))

    def complete_session(self, session_id: str) -> None:
        if self.research is not None:
            try:
                self.research.complete_session(session_id)
            except Exception:
                pass
        if self.db is not None:
            # marcar completada re-guardando la sesión con completed_at
            rows = self.db.list_sessions()
            for row in rows:
                if row["id"] == session_id:
                    self.db.save_session(
                        session_id,
                        row["name"],
                        row["started_at"],
                        _now(),
                    )
                    break

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    def list_sessions(self) -> list[dict[str, Any]]:
        if self.db is not None:
            return self.db.list_sessions()
        sessions = []
        if self.research is not None:
            for sid, s in self.research.sessions.items():
                sessions.append(
                    {
                        "id": sid,
                        "name": s.config.session_name or f"Sesión {sid}",
                        "started_at": s.started_at,
                        "completed_at": s.completed_at,
                    }
                )
        return sessions

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        if self.research is not None:
            s = self.research.sessions.get(session_id)
            if s is not None:
                return self.research.export_session(session_id)
        if self.db is not None:
            for row in self.db.list_sessions():
                if row["id"] == session_id:
                    return {
                        "session_id": session_id,
                        "config": {
                            "profile_a": "",
                            "profile_b": "",
                            "profile_control": "",
                            "order": [],
                        },
                        "started_at": row["started_at"],
                        "completed_at": row["completed_at"],
                        "trials": {},
                        "followups": {},
                        "results": self.db.get_session_results(session_id),
                    }
        return None

    # ------------------------------------------------------------------
    # Analítica resumida
    # ------------------------------------------------------------------
    def summary(self) -> dict[str, Any]:
        sessions = self.list_sessions()
        total = len(sessions)
        completed = sum(1 for s in sessions if s.get("completed_at"))
        return {
            "total_sessions": total,
            "completed_sessions": completed,
            "persistence_version": "1.0.0",
        }

    # ------------------------------------------------------------------
    # Exportación
    # ------------------------------------------------------------------
    def export_json(self, path: str) -> None:
        payload = {
            "exported_at": _now(),
            "sessions": self.list_sessions(),
            "summary": self.summary(),
        }
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    def export_csv(self, path: str) -> None:
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                ["session_id", "name", "started_at", "completed_at", "trials", "results"]
            )
            for s in self.list_sessions():
                sid = s["id"]
                results = self.db.get_session_results(sid) if self.db is not None else []
                writer.writerow(
                    [
                        sid,
                        s.get("name", ""),
                        s.get("started_at", ""),
                        s.get("completed_at", ""),
                        len(results),
                        json.dumps(results, ensure_ascii=False),
                    ]
                )
