r"""Génère les livrables de démonstration MED (DOCX, XLSX, graphiques).

Usage :
    .\.venv\Scripts\python.exe examples\generate_demo_outputs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from med.calculations.engine import analyse_project
from med.core.demo import demo_project
from med.reports.docx_report import generate_docx
from med.reports.xlsx_report import generate_xlsx
from med.viz.plots import plot_diagrams, plot_envelope, plot_model, save_figure


def main() -> None:
    output = Path("med_output")
    output.mkdir(parents=True, exist_ok=True)

    project = demo_project()
    report = analyse_project(project, step_m=0.5)

    model_figure = plot_model(project)
    diagram_figure = plot_diagrams(report)
    envelope_figure = plot_envelope(report)

    docx_path = generate_docx(
        project,
        report,
        output / "note_de_calcul_demo.docx",
        {"modele": model_figure, "diagrammes": diagram_figure},
    )
    xlsx_path = generate_xlsx(project, report, output / "calcul_med_demo.xlsx")

    written: list[str] = []
    for name, figure in (
        ("modele", model_figure),
        ("diagrammes", diagram_figure),
        ("enveloppe", envelope_figure),
    ):
        written.extend(save_figure(figure, output / name))
        figure.clear()

    print(f"Statut global : {report.overall_status.value}")
    print(f"DOCX : {docx_path} ({docx_path.stat().st_size} octets)")
    print(f"XLSX : {xlsx_path} ({xlsx_path.stat().st_size} octets)")
    print(f"Graphiques : {len(written)} fichiers dans {output}/")
    for warning in report.warnings:
        print(f"  - {warning}")


if __name__ == "__main__":
    main()
