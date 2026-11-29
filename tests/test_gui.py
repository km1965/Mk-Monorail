"""Test de demarrage de l'interface en mode hors ecran."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
)

from med.core.enums import VerificationStatus
from med.ui.main_window import MainWindow
from med.ui.panels import VerificationDialog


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


def _active_widgets(panel: object, widget_type: type) -> list:
    """Widgets appartenant au panneau courant (hors anciens widgets supprimes)."""
    found: list = []
    layout = panel._layout
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None:
            continue
        group = item.widget()
        if isinstance(group, widget_type):
            found.append(group)
        if group is not None:
            found.extend(group.findChildren(widget_type))
    return found


def test_properties_are_editable_without_rebuilding_panel(app: QApplication, tmp_path: Path) -> None:
    """La saisie doit etre appliquee sans detruire le champ en cours d'edition."""
    window = MainWindow(str(tmp_path / "editable.sqlite3"))
    try:
        name_edit = _active_widgets(window.properties, QLineEdit)[0]
        name_edit.setText("Projet modifie")
        name_edit.editingFinished.emit()
        assert window.project.metadata.name == "Projet modifie"
        assert _active_widgets(window.properties, QLineEdit)[0] is name_edit

        reference_edit = _active_widgets(window.properties, QLineEdit)[1]
        reference_edit.setText("REF-TEST-002")
        reference_edit.editingFinished.emit()
        assert window.project.metadata.reference == "REF-TEST-002"
        assert _active_widgets(window.properties, QLineEdit)[1] is reference_edit

        window.tree.select("charges")
        app.processEvents()
        bct_combo = _active_widgets(window.properties, QComboBox)[1]
        bct_combo.setCurrentIndex(1)
        assert window.project.dynamic.bct_confirmation is True

        window.tree.select("geometrie")
        app.processEvents()
        span_spin = _active_widgets(window.properties, QDoubleSpinBox)[1]
        span_spin.setValue(9.5)
        assert window.project.geometry.spans_m[0] == 9.5

        add_span = next(b for b in _active_widgets(window.properties, QPushButton) if b.text() == "+ Travée")
        add_span.click()
        assert len(window.project.geometry.spans_m) == 3
        assert len(window.project.geometry.supports) == 4
    finally:
        window.dirty = False
        window.close()


def test_verification_dialog_exposes_traceability(app: QApplication, tmp_path: Path) -> None:
    """La fiche doit afficher formule, substitution et intrants de la verification."""
    window = MainWindow(str(tmp_path / "fiche.sqlite3"))
    try:
        window.run_calculation()
        verification = next(v for v in window.report.verifications if v.formula and v.substitution)
        dialog = VerificationDialog(verification, window.report, window)
        texts = [view.toPlainText() for view in dialog.findChildren(QPlainTextEdit)]
        assert verification.formula in texts
        assert verification.substitution in texts
        assert dialog.windowTitle().endswith(verification.name)
        dialog.close()
    finally:
        window.dirty = False
        window.close()


def test_position_sweep_is_available(app: QApplication, tmp_path: Path) -> None:
    """Le parcours du palan est trace a partir de l'enveloppe, sans recalcul."""
    window = MainWindow(str(tmp_path / "parcours.sqlite3"))
    try:
        window.run_calculation()
        figure = window.position_canvas.figure
        assert figure.axes
        assert len(figure.axes[0].lines) >= 2
        assert "Parcours du palan" in figure.axes[0].get_title()
        window._go_to_critical_position()
        assert window.status_message.text().startswith("Palan placé")
    finally:
        window.dirty = False
        window.close()


def test_all_property_categories_can_be_loaded(app: QApplication, tmp_path: Path) -> None:
    """Chaque categorie de l'arborescence doit presenter des champs utilisables."""
    window = MainWindow(str(tmp_path / "categories.sqlite3"))
    try:
        for key in (
            "projet", "geometrie", "materiaux", "profil", "charges",
            "combinaisons", "consoles", "ancrages", "poteau", "resultats",
        ):
            window.tree.select(key)
            app.processEvents()
            assert window.properties._setters or key == "resultats"
    finally:
        window.dirty = False
        window.close()
