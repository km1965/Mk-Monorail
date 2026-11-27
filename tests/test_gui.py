"""Test de demarrage de l'interface en mode hors ecran."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402

from PySide6.QtWidgets import QApplication  # noqa: E402

from med.core.enums import VerificationStatus  # noqa: E402
from med.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(scope="module")
def app() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_main_window_starts_and_calculates(app: QApplication, tmp_path: Path) -> None:
    window = MainWindow(str(tmp_path / "gui.sqlite3"))
    try:
        assert window.windowTitle().startswith("MONORAIL ENGINEERING DESIGN")
        assert not window.windowIcon().isNull()
        assert window.tabs.count() == 5
        window.run_calculation()
        assert window.report is not None
        assert window.report.verifications
        assert window.report.overall_status in set(VerificationStatus)
        assert window.results_table.rowCount() == len(window.report.verifications)
        assert window.status_message.text().startswith("Calcul terminé")
    finally:
        window.dirty = False  # evite la boite de confirmation en mode hors ecran
        window.close()
