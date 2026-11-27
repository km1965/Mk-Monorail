"""Persistance SQLite des projets et de l'historique des calculs."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from med.core.models import MonorailProject

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    data_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    version TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS calculations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    digest TEXT NOT NULL,
    data_json TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);
"""


class ProjectStore:
    """Acces simple et robuste a la base SQLite MED."""

    def __init__(self, database: str | Path = "med_projects.sqlite3") -> None:
        self.path = Path(database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    def create(self, project: MonorailProject) -> int:
        now = self._now()
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO projects (name, data_json, created_at, updated_at, version) VALUES (?, ?, ?, ?, ?)",
                (project.metadata.name, project.model_dump_json(), now, now, "0.1"),
            )
            return int(cursor.lastrowid)

    def update(self, project_id: int, project: MonorailProject) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE projects SET name=?, data_json=?, updated_at=? WHERE id=?",
                (project.metadata.name, project.model_dump_json(), self._now(), project_id),
            )

    def save(self, project: MonorailProject, project_id: int | None = None) -> int:
        """Cree ou met a jour un projet."""
        if project_id is None:
            return self.create(project)
        with self._connect() as conn:
            exists = conn.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
        if exists:
            self.update(project_id, project)
            return project_id
        return self.create(project)

    def load(self, project_id: int) -> MonorailProject:
        with self._connect() as conn:
            row = conn.execute("SELECT data_json FROM projects WHERE id=?", (project_id,)).fetchone()
        if row is None:
            raise KeyError(f"Projet {project_id} introuvable")
        return MonorailProject.model_validate_json(row["data_json"])

    def list_projects(self, include_archived: bool = False) -> list[dict[str, Any]]:
        query = "SELECT id, name, created_at, updated_at, archived FROM projects"
        if not include_archived:
            query += " WHERE archived=0"
        query += " ORDER BY updated_at DESC"
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(query).fetchall()]

    def duplicate(self, project_id: int, new_name: str | None = None) -> int:
        project = self.load(project_id)
        if new_name:
            project.metadata.name = new_name
        else:
            project.metadata.name += " (copie)"
        return self.create(project)

    def archive(self, project_id: int, archived: bool = True) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE projects SET archived=? WHERE id=?", (int(archived), project_id))

    def delete(self, project_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM calculations WHERE project_id=?", (project_id,))
            conn.execute("DELETE FROM projects WHERE id=?", (project_id,))

    def save_report(self, project_id: int, report: dict[str, Any]) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO calculations (project_id, created_at, digest, data_json) VALUES (?, ?, ?, ?)",
                (
                    project_id,
                    self._now(),
                    report.get("project_digest", ""),
                    json.dumps(report, ensure_ascii=False),
                ),
            )
            return int(cursor.lastrowid)

    def list_reports(self, project_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, digest FROM calculations WHERE project_id=? ORDER BY id DESC",
                (project_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def load_report(self, report_id: int) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT data_json FROM calculations WHERE id=?", (report_id,)).fetchone()
        if row is None:
            raise KeyError(f"Calcul {report_id} introuvable")
        return json.loads(row["data_json"])

    def export_json(self, project_id: int, path: str | Path) -> Path:
        project = self.load(project_id)
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(project.model_dump_json(indent=2), encoding="utf-8")
        return output

    def import_json(self, path: str | Path) -> int:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        project = MonorailProject.model_validate(payload)
        return self.create(project)
