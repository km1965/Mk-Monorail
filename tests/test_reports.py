"""Tests des exports Word, Excel, graphiques et SQLite."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from openpyxl import load_workbook

from med.calculations.engine import analyse_project
from med.core.demo import demo_project
from med.persistence.store import ProjectStore
from med.reports.docx_report import generate_docx
from med.reports.xlsx_report import generate_xlsx
from med.viz.plots import plot_diagrams, plot_model, save_figure


def test_exports(tmp_path: Path):
    project = demo_project()
    report = analyse_project(project, step_m=2.0, refine=False)

    docx_path = generate_docx(project, report, tmp_path / "note.docx", {"modele": plot_model(project)})
    assert docx_path.stat().st_size > 10_000
    assert len(Document(docx_path).paragraphs) > 40

    xlsx_path = generate_xlsx(project, report, tmp_path / "calcul.xlsx")
    workbook = load_workbook(xlsx_path)
    assert len(workbook.sheetnames) == 15
    assert "Synthese" in workbook.sheetnames
    assert workbook["Synthese"].max_row >= 5

    figure = plot_diagrams(report)
    written = save_figure(figure, tmp_path / "diagrammes", formats=("png", "pdf"))
    assert len(written) == 2
    assert all(Path(p).stat().st_size > 1000 for p in written)
    figure.clear()


def test_sqlite_roundtrip(tmp_path: Path):
    store = ProjectStore(tmp_path / "test.sqlite3")
    project = demo_project()
    project_id = store.create(project)
    loaded = store.load(project_id)
    assert loaded.digest() == project.digest()
    assert store.list_projects()[0]["id"] == project_id
    copy_id = store.duplicate(project_id, "Copie test")
    assert store.load(copy_id).metadata.name == "Copie test"
    exported = store.export_json(project_id, tmp_path / "projet.json")
    assert exported.exists()
    imported_id = store.import_json(exported)
    assert store.load(imported_id).digest() == project.digest()
    report = analyse_project(project, step_m=3.0, refine=False).as_dict()
    report_id = store.save_report(project_id, report)
    assert store.load_report(report_id)["project_digest"] == report["project_digest"]
    store.archive(project_id)
    assert project_id not in [row["id"] for row in store.list_projects()]
