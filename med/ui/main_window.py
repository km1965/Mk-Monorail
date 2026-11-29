"""Fenetre principale MED : menus, arborescence, vues, proprietes, calculs."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import QModelIndex, Qt, Signal
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import med
from med.calculations.engine import analyse_project
from med.core.codes import REFERENCE_REGISTRY
from med.core.demo import demo_project
from med.core.enums import ConcreteStandard
from med.core.models import MonorailProject
from med.core.results import CalculationReport
from med.libraries.materials import CONCRETES, REINFORCEMENTS, STEELS
from med.libraries.sections import SECTIONS, import_sections_csv
from med.persistence.store import ProjectStore
from med.reports.docx_report import generate_docx
from med.reports.xlsx_report import generate_xlsx
from med.ui.model_view import ModelView
from med.ui.panels import (
    DashboardWidget,
    PropertyPanel,
    ResultsTable,
    TreePanel,
    VerificationDialog,
)
from med.viz.plots import (
    plot_diagrams,
    plot_envelope,
    plot_model,
    plot_position_sweep,
    save_figure,
)


def resource_path(relative: str) -> Path:
    """Résout une ressource embarquée PyInstaller ou présente dans le dépôt."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / relative


def application_icon() -> QIcon:
    """Icône MED avec monogramme MK, utilisable en fenêtre et sur Windows."""
    return QIcon(str(resource_path("assets/med_icon.png")))


class SettingsDialog(QDialog):
    """Parametres regimelementaires et hypotheses du calcul."""

    def __init__(self, project: MonorailProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Paramètres du calcul")
        self.project = project
        layout = QFormLayout(self)
        self.annex = QComboBox()
        self.annex.setEditable(True)
        self.annex.addItems([project.regulatory.national_annex, "Maroc - annexe francaise", "France - annexe francaise"])
        layout.addRow("Annexe nationale", self.annex)
        self.territory = QComboBox()
        self.territory.setEditable(True)
        self.territory.addItems([project.regulatory.territory, "Maroc", "France", "Autre"])
        layout.addRow("Territoire", self.territory)
        self.base_annex = QComboBox()
        self.base_annex.setEditable(True)
        self.base_annex.addItems([project.regulatory.base_annex, "France", "Autre"])
        layout.addRow("Base normative", self.base_annex)
        self.zones: dict[str, QComboBox] = {}
        for key, label in (
            ("sismicite", "Zone sismique"),
            ("vent", "Zone de vent"),
            ("neige", "Zone de neige"),
            ("temperature", "Zone de temperature"),
            ("topographie", "Topographie du site"),
        ):
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems([project.regulatory.territorial_zones.get(key, ""), "A fournir"])
            layout.addRow(label, combo)
            self.zones[key] = combo
        self.zones_ok = QCheckBox("Zones territoriales confirmees")
        self.zones_ok.setChecked(project.regulatory.zones_confirmed)
        layout.addRow("Zones", self.zones_ok)
        self.concrete_code = QComboBox()
        self.concrete_code.addItems([code.value for code in ConcreteStandard])
        self.concrete_code.setCurrentText(project.concrete.design_code.value)
        layout.addRow("Norme du beton", self.concrete_code)
        self.edition = QComboBox()
        self.edition.setEditable(True)
        self.edition.addItems([project.regulatory.edition, "A confirmer contractuellement"])
        layout.addRow("Édition des normes", self.edition)
        self.gamma_g = QComboBox()
        self.gamma_g.setEditable(True)
        self.gamma_g.addItems([str(r.gamma_g) for r in project.regulatory.rules])
        layout.addRow("gamma_G (ELU)", self.gamma_g)
        self.gamma_q = QComboBox()
        self.gamma_q.setEditable(True)
        self.gamma_q.addItems([str(r.gamma_q) for r in project.regulatory.rules])
        layout.addRow("gamma_Q (ELU)", self.gamma_q)
        self.dynamic_ok = QCheckBox("Coefficients dynamiques justifiés (responsabilité utilisateur)")
        self.dynamic_ok.setChecked(project.dynamic.justifie)
        layout.addRow("Dynamique", self.dynamic_ok)
        self.bct = QComboBox()
        self.bct.addItems(["Visa BCT en attente", "Confirmé par le BCT", "Rejeté par le BCT"])
        self.bct.setCurrentIndex(
            {None: 0, True: 1, False: 2}[project.dynamic.bct_confirmation]
        )
        layout.addRow("Contrôle BCT", self.bct)
        self.section_ok = QCheckBox("Propriétés du profilé certifiées")
        self.section_ok.setChecked(project.section.verified)
        layout.addRow("Profilé", self.section_ok)
        self.limit = QComboBox()
        self.limit.setEditable(True)
        self.limit.addItems([str(project.limits.deflection_span_ratio or ""), "500", "400", "300"])
        layout.addRow("Limite de flèche L/x", self.limit)
        self.notes = QPlainTextEdit(project.regulatory.notes)
        layout.addRow("Notes", self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def apply(self) -> None:
        self.project.regulatory.national_annex = self.annex.currentText()
        self.project.regulatory.territory = self.territory.currentText()
        self.project.regulatory.base_annex = self.base_annex.currentText()
        self.project.regulatory.territorial_zones = {
            key: combo.currentText() for key, combo in self.zones.items()
        }
        self.project.regulatory.zones_confirmed = self.zones_ok.isChecked()
        self.project.regulatory.edition = self.edition.currentText()
        self.project.regulatory.notes = self.notes.toPlainText()
        self.project.concrete.design_code = ConcreteStandard(self.concrete_code.currentText())
        for rule in self.project.regulatory.rules:
            if rule.kind.value.startswith("ELU"):
                try:
                    rule.gamma_g = float(self.gamma_g.currentText())
                    rule.gamma_q = float(self.gamma_q.currentText())
                except ValueError:
                    pass
            rule.confirmed = True
        self.project.dynamic.justifie = self.dynamic_ok.isChecked()
        self.project.dynamic.bct_confirmation = {0: None, 1: True, 2: False}[self.bct.currentIndex()]
        self.project.section.verified = self.section_ok.isChecked()
        try:
            self.project.limits.deflection_span_ratio = float(self.limit.currentText()) or None
        except ValueError:
            pass


class LibrariesDialog(QDialog):
    """Consultation des bibliotheques et import de catalogues."""

    def __init__(self, project: MonorailProject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bibliothèques")
        self.project = project
        self.setMinimumWidth(760)
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        steel_table = QTableWidget(len(STEELS), 4)
        steel_table.setHorizontalHeaderLabels(["Acier", "fy [MPa]", "fu [MPa]", "Source"])
        for row, (name, material) in enumerate(STEELS.items()):
            for col, value in enumerate([name, material.fy, material.fu, material.source]):
                steel_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.tabs.addTab(steel_table, "Aciers")

        concrete_table = QTableWidget(len(CONCRETES), 3)
        concrete_table.setHorizontalHeaderLabels(["Béton", "fck [MPa]", "Source"])
        for row, (name, material) in enumerate(CONCRETES.items()):
            for col, value in enumerate([name, material.fck, material.source]):
                concrete_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.tabs.addTab(concrete_table, "Bétons")

        rebar_table = QTableWidget(len(REINFORCEMENTS), 3)
        rebar_table.setHorizontalHeaderLabels(["Armatures", "fyk [MPa]", "Source"])
        for row, (name, material) in enumerate(REINFORCEMENTS.items()):
            for col, value in enumerate([name, material.fyk, material.source]):
                rebar_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.tabs.addTab(rebar_table, "Armatures")

        self.section_table = QTableWidget(len(SECTIONS), 5)
        self.section_table.setHorizontalHeaderLabels(["Profil", "Famille", "h [mm]", "A [mm2]", "Certifié"])
        self._fill_sections(SECTIONS)
        self.tabs.addTab(self.section_table, "Profilés")

        ref_table = QTableWidget(len(REFERENCE_REGISTRY), 3)
        ref_table.setHorizontalHeaderLabels(["Norme", "Domaine", "Texte intégral disponible"])
        for row, ref in enumerate(REFERENCE_REGISTRY.values()):
            for col, value in enumerate([ref.code, ref.scope, "OUI" if ref.full_text_available else "NON"]):
                ref_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.tabs.addTab(ref_table, "Références normatives")

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _fill_sections(self, sections: dict) -> None:
        self.catalogue = sections
        self.section_table.setRowCount(len(sections))
        for row, section in enumerate(sections.values()):
            values = [section.name, section.family, section.h_mm, section.A_mm2, "OUI" if section.verified else "NON"]
            for col, value in enumerate(values):
                self.section_table.setItem(row, col, QTableWidgetItem(str(value)))

    def apply(self) -> None:
        row = self.section_table.currentRow()
        if row >= 0 and hasattr(self, "catalogue"):
            section = list(self.catalogue.values())[row]
            self.project.section = section.model_copy(deep=True)
        steel = STEELS.get(self.project.steel.name)
        if steel:
            self.project.steel = steel.model_copy(deep=True)
        concrete = CONCRETES.get(self.project.concrete.name)
        if concrete:
            self.project.concrete = concrete.model_copy(deep=True)
        rebar = REINFORCEMENTS.get(self.project.reinforcement.name)
        if rebar:
            self.project.reinforcement = rebar.model_copy(deep=True)


class MainWindow(QMainWindow):
    """Application principale MED."""

    calculationFinished = Signal(object)

    def __init__(self, database: str = "med_projects.sqlite3") -> None:
        super().__init__()
        self.store = ProjectStore(database)
        self.project: MonorailProject = demo_project()
        self.report: CalculationReport | None = None
        self.current_project_id: int | None = None
        self.dirty = False
        self.output_dir = Path("med_output")
        self.setWindowTitle(f"{med.APP_NAME} v{med.__version__}")
        self.setWindowIcon(application_icon())
        self.resize(1500, 900)
        self._build_ui()
        self._build_actions()
        self._connect()
        self._load_style()
        self.refresh()
        self._reload_properties()

    # ---------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        self.tree = TreePanel()
        self.tree.setMinimumWidth(210)
        self.properties = PropertyPanel()
        self.properties.setMinimumWidth(300)
        self.model_view = ModelView()

        self.dashboard = DashboardWidget()
        self.results_table = ResultsTable()
        self.warnings_view = QPlainTextEdit()
        self.warnings_view.setReadOnly(True)
        self.warnings_view.setPlaceholderText("Avertissements et messages de calcul")

        self.diagram_widget = QWidget()
        diagram_layout = QVBoxLayout(self.diagram_widget)
        self.diagram_canvas = FigureCanvasQTAgg(Figure(figsize=(9, 10)))
        diagram_layout.addWidget(NavigationToolbar2QT(self.diagram_canvas, self.diagram_widget))
        diagram_layout.addWidget(self.diagram_canvas)

        envelope_widget = QWidget()
        envelope_layout = QVBoxLayout(envelope_widget)
        self.envelope_canvas = FigureCanvasQTAgg(Figure(figsize=(9, 4)))
        envelope_layout.addWidget(NavigationToolbar2QT(self.envelope_canvas, envelope_widget))
        envelope_layout.addWidget(self.envelope_canvas)
        self.position_canvas = FigureCanvasQTAgg(Figure(figsize=(9, 3.6)))
        envelope_layout.addWidget(NavigationToolbar2QT(self.position_canvas, envelope_widget))
        envelope_layout.addWidget(self.position_canvas)
        position_actions = QHBoxLayout()
        critical_button = QPushButton("Placer le palan au point critique")
        critical_button.clicked.connect(self._go_to_critical_position)
        position_actions.addWidget(critical_button)
        position_actions.addStretch(1)
        envelope_layout.addLayout(position_actions)

        synthesis_widget = QWidget()
        synthesis_layout = QVBoxLayout(synthesis_widget)
        synthesis_layout.addWidget(self.results_table, 3)
        synthesis_layout.addWidget(QLabel("Avertissements :"), 0)
        synthesis_layout.addWidget(self.warnings_view, 1)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.dashboard, "Tableau de bord")
        self.tabs.addTab(self.model_view, "Modèle")
        self.tabs.addTab(self.diagram_widget, "Diagrammes")
        self.tabs.addTab(envelope_widget, "Enveloppes")
        self.tabs.addTab(synthesis_widget, "Synthèse")

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.tree)
        splitter.addWidget(self.tabs)
        splitter.addWidget(self.properties)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        splitter.setStretchFactor(2, 1)
        self.setCentralWidget(splitter)

        self.status_message = QLabel("Prêt")
        self.status_state = QLabel("Non calculé")
        self.statusBar().addWidget(self.status_message, 1)
        self.statusBar().addPermanentWidget(self.status_state)

    def _build_actions(self) -> None:
        def action(label: str, callback, shortcut: str = "") -> QAction:
            act = QAction(label, self)
            if shortcut:
                act.setShortcut(shortcut)
            act.triggered.connect(callback)
            return act

        file_menu = self.menuBar().addMenu("&Fichier")
        file_menu.addAction(action("Nouveau projet", self.new_project, "Ctrl+N"))
        file_menu.addAction(action("Ouvrir projet...", self.open_project, "Ctrl+O"))
        file_menu.addAction(action("Enregistrer", self.save_project, "Ctrl+S"))
        file_menu.addAction(action("Enregistrer sous...", self.save_project_as))
        file_menu.addAction(action("Exporter JSON...", self.export_json))
        file_menu.addAction(action("Importer JSON...", self.import_json))
        file_menu.addSeparator()
        file_menu.addAction(action("Quitter", self.close, "Ctrl+Q"))

        library_menu = self.menuBar().addMenu("&Bibliothèques")
        library_menu.addAction(action("Matériaux et profilés", self.show_libraries))
        library_menu.addAction(action("Importer un catalogue CSV...", self.import_catalogue))

        calc_menu = self.menuBar().addMenu("&Calcul")
        calc_menu.addAction(action("Exécuter le calcul", self.run_calculation, "F5"))
        calc_menu.addAction(action("Paramètres", self.show_settings))

        results_menu = self.menuBar().addMenu("&Résultats")
        results_menu.addAction(action("Diagrammes", lambda: self.tabs.setCurrentIndex(2)))
        results_menu.addAction(action("Enveloppes", lambda: self.tabs.setCurrentIndex(3)))
        results_menu.addAction(action("Synthèse", lambda: self.tabs.setCurrentIndex(4)))

        report_menu = self.menuBar().addMenu("&Rapports")
        report_menu.addAction(action("Rapport Word (DOCX)...", self.export_docx))
        report_menu.addAction(action("Classeur Excel (XLSX)...", self.export_xlsx))
        report_menu.addAction(action("Graphiques PNG/PDF...", self.export_figures))

        help_menu = self.menuBar().addMenu("&Aide")
        help_menu.addAction(action("À propos", self.about))
        help_menu.addAction(action("Guide utilisateur", self.show_guide))

        toolbar = self.addToolBar("Outils")
        for label, callback in (
            ("Nouveau", self.new_project), ("Ouvrir", self.open_project), ("Enregistrer", self.save_project),
            ("Calculer", self.run_calculation), ("Rapport Word", self.export_docx), ("Excel", self.export_xlsx),
        ):
            toolbar.addAction(action(label, callback))

    def _connect(self) -> None:
        self.tree.currentItemChanged.connect(lambda *_: self._on_tree_changed())
        self.properties.dataChanged.connect(self._on_data_changed)
        self.properties.layoutChanged.connect(self._on_layout_changed)
        self.properties.inputError.connect(
            lambda message: self.status_message.setText(f"Valeur refusée : {message}")
        )
        self.results_table.doubleClicked.connect(self._show_verification_detail)
        self.model_view.positionChanged.connect(self._on_hoist_moved)
        self.calculationFinished.connect(self._on_calculation_finished)

    def _load_style(self) -> None:
        style_path = Path(__file__).with_name("style.qss")
        if style_path.exists():
            self.setStyleSheet(style_path.read_text(encoding="utf-8"))

    # ------------------------------------------------------------ actions
    def _on_tree_changed(self) -> None:
        self.properties.collect()
        self._reload_properties()

    def _reload_properties(self) -> None:
        """Reconstruit le panneau uniquement quand la structure du projet change."""
        self.properties.set_project(self.project, self.tree.current_key())

    def _on_data_changed(self) -> None:
        """Applique la saisie sans reconstruire le panneau sous les doigts."""
        self.status_message.setText("Données modifiées - relancer le calcul (F5)")
        self.properties.collect()
        self.dirty = True
        self.dashboard.update(self.project, self.report)
        if self.tree.current_key() == "geometrie":
            self.model_view.set_project(self.project)

    def _on_layout_changed(self) -> None:
        """Ajout/suppression d'éléments : le panneau doit être reconstruit."""
        self.status_message.setText("Structure modifiée - relancer le calcul (F5)")
        self.properties.collect()
        self.dirty = True
        self._reload_properties()
        self.dashboard.update(self.project, self.report)
        self.model_view.set_project(self.project)

    def _on_hoist_moved(self, position: float) -> None:
        self.status_message.setText(f"Palan déplacé à x = {position:.2f} m")

    def _show_verification_detail(self, index: QModelIndex) -> None:
        """Ouvre la fiche complete de la verification selectionnee."""
        if self.report is None or not index.isValid():
            return
        row = index.row()
        if 0 <= row < len(self.report.verifications):
            dialog = VerificationDialog(self.report.verifications[row], self.report, self)
            dialog.exec()

    def _go_to_critical_position(self) -> None:
        """Replace le palan sur la position critique de l'enveloppe calculee."""
        if self.report is None:
            return
        position = self.report.envelope.get("critical_position_m")
        if position is None:
            return
        position = float(position)
        self.model_view.set_position(position)
        self.status_message.setText(f"Palan placé à la position critique x={position:.2f} m")

    def refresh(self) -> None:
        self.model_view.set_project(self.project)
        self.dashboard.update(self.project, self.report)
        if self.report is None:
            self.results_table.setRowCount(0)
            self.warnings_view.setPlainText("")
        else:
            self.results_table.update(self.report)
            self.warnings_view.setPlainText("\n".join("• " + w for w in self.report.warnings))
            self.status_state.setText(self.report.overall_status.value)
            self._refresh_diagrams()

    def _refresh_diagrams(self) -> None:
        if self.report is None:
            return
        old = self.diagram_canvas.figure
        figure = plot_diagrams(self.report)
        self.diagram_canvas.figure = figure
        self.diagram_canvas.draw_idle()
        old.clear()
        plt.close(old)
        old_envelope = self.envelope_canvas.figure
        envelope = plot_envelope(self.report)
        self.envelope_canvas.figure = envelope
        self.envelope_canvas.draw_idle()
        old_envelope.clear()
        plt.close(old_envelope)
        old_position = self.position_canvas.figure
        position = plot_position_sweep(self.report)
        self.position_canvas.figure = position
        self.position_canvas.draw_idle()
        old_position.clear()
        plt.close(old_position)

    def run_calculation(self) -> None:
        try:
            self.properties.collect()
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            self.status_message.setText("Calcul en cours...")
            report = analyse_project(self.project)
            self.calculationFinished.emit(report)
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Erreur de calcul", str(exc))
            self.status_message.setText("Erreur de calcul")
        finally:
            QApplication.restoreOverrideCursor()

    def _on_calculation_finished(self, report: CalculationReport) -> None:
        self.report = report
        self.dirty = True
        self.refresh()
        self.status_message.setText(
            f"Calcul terminé : {len(report.verifications)} vérifications, "
            f"position critique x={report.envelope.get('critical_position_m', 0):.2f} m"
        )
        self.tabs.setCurrentIndex(4)

    def new_project(self) -> None:
        if self.dirty and QMessageBox.question(
            self, "Nouveau projet", "Les modifications non enregistrées seront perdues. Continuer ?"
        ) != QMessageBox.StandardButton.Yes:
            return
        from med.core.enums import MonorailType
        from med.core.models import Geometry, default_section

        self.project = MonorailProject(
            section=default_section(),
            geometry=Geometry(monorail_type=MonorailType.PORTE),
        )
        self.project.geometry.brackets.clear()
        self.current_project_id = None
        self.report = None
        self.dirty = False
        self.status_state.setText("Non calculé")
        self.refresh()
        self._reload_properties()

    def open_project(self) -> None:
        projects = self.store.list_projects()
        if not projects:
            QMessageBox.information(self, "Ouvrir", "Aucun projet enregistré.")
            return
        labels = [f"{row['id']} - {row['name']} ({row['updated_at']})" for row in projects]
        choice, ok = QInputDialog.getItem(self, "Ouvrir un projet", "Projet", labels, 0, False)
        if not ok:
            return
        project_id = int(choice.split(" - ")[0])
        self.project = self.store.load(project_id)
        self.current_project_id = project_id
        self.report = None
        self.dirty = False
        self.status_state.setText("Non calculé")
        self.refresh()
        self._reload_properties()
        self.status_message.setText(f"Projet {project_id} ouvert")

    def save_project(self) -> None:
        try:
            self.properties.collect()
            if self.current_project_id is None:
                self.current_project_id = self.store.create(self.project)
            else:
                self.store.update(self.current_project_id, self.project)
            self.dirty = False
            self.status_message.setText(f"Projet enregistré (id={self.current_project_id})")
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Enregistrement", str(exc))

    def save_project_as(self) -> None:
        name, ok = QInputDialog.getText(self, "Enregistrer sous", "Nom du projet", text=self.project.metadata.name)
        if not ok or not name:
            return
        self.project.metadata.name = name
        self.current_project_id = None
        self.save_project()

    def export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Exporter le projet", "projet_med.json", "JSON (*.json)")
        if path:
            self.store.export_json(self.current_project_id or self.store.create(self.project), path)
            self.status_message.setText(f"Projet exporté : {path}")

    def import_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importer un projet", "", "JSON (*.json)")
        if not path:
            return
        try:
            self.current_project_id = self.store.import_json(path)
            self.project = self.store.load(self.current_project_id)
            self.report = None
            self.refresh()
            self._reload_properties()
            self.status_message.setText(f"Projet importé : {path}")
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Import", str(exc))

    def show_settings(self) -> None:
        dialog = SettingsDialog(self.project, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            dialog.apply()
            self.dirty = True
            self._reload_properties()
            self.status_message.setText("Paramètres mis à jour")

    def show_libraries(self) -> None:
        dialog = LibrariesDialog(self.project, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            dialog.apply()
            self.refresh()
            self._reload_properties()
            self.status_message.setText("Bibliothèque appliquée au projet")

    def import_catalogue(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importer un catalogue", "", "CSV (*.csv)")
        if not path:
            return
        try:
            imported = import_sections_csv(path, verified=False)
            SECTIONS.update(imported)
            QMessageBox.information(
                self, "Import", f"{len(imported)} profilés importés. Ils restent marqués NON certifiés."
            )
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Import du catalogue", str(exc))

    def export_docx(self) -> None:
        if self.report is None:
            QMessageBox.warning(self, "Rapport Word", "Exécuter d'abord le calcul (F5).")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Rapport Word", str(self.output_dir / "note_de_calcul.docx"), "DOCX (*.docx)")
        if not path:
            return
        try:
            figures = {"model": plot_model(self.project), "diagrams": plot_diagrams(self.report)}
            generate_docx(self.project, self.report, path, figures)
            for figure in figures.values():
                figure.clear()
            self.status_message.setText(f"Rapport Word généré : {path}")
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Rapport Word", str(exc))

    def export_xlsx(self) -> None:
        if self.report is None:
            QMessageBox.warning(self, "Classeur Excel", "Exécuter d'abord le calcul (F5).")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Classeur Excel", str(self.output_dir / "calcul_med.xlsx"), "XLSX (*.xlsx)")
        if not path:
            return
        try:
            generate_xlsx(self.project, self.report, path)
            if self.current_project_id is not None:
                self.store.save_report(self.current_project_id, self.report.as_dict())
            self.status_message.setText(f"Classeur Excel généré : {path}")
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Classeur Excel", str(exc))

    def export_figures(self) -> None:
        if self.report is None:
            QMessageBox.warning(self, "Graphiques", "Exécuter d'abord le calcul (F5).")
            return
        directory = QFileDialog.getExistingDirectory(self, "Dossier des graphiques", str(self.output_dir))
        if not directory:
            return
        try:
            figures = {
                "modele": plot_model(self.project),
                "diagrammes": plot_diagrams(self.report),
                "enveloppe": plot_envelope(self.report),
                "parcours_palan": plot_position_sweep(self.report),
            }
            written: list[str] = []
            for name, figure in figures.items():
                written.extend(save_figure(figure, Path(directory) / name))
                figure.clear()
            self.status_message.setText(f"{len(written)} graphiques exportés dans {directory}")
        except Exception as exc:  # noqa: BLE001 - erreur utilisateur affichee
            QMessageBox.critical(self, "Graphiques", str(exc))

    def about(self) -> None:
        QMessageBox.about(
            self,
            "À propos",
            f"{med.APP_NAME} v{med.__version__}\n\n"
            "Logiciel de calcul de monorails industriels.\n"
            "Les résultats nécessitent la validation d'un ingénieur structure compétent.",
        )

    def show_guide(self) -> None:
        guide = resource_path("docs/GUIDE_UTILISATEUR.md")
        if not guide.exists():
            QMessageBox.information(self, "Guide", "Guide utilisateur introuvable (docs/GUIDE_UTILISATEUR.md).")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Guide utilisateur")
        dialog.resize(800, 600)
        layout = QVBoxLayout(dialog)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(guide.read_text(encoding="utf-8"))
        layout.addWidget(view)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.close)
        layout.addWidget(buttons)
        dialog.exec()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.dirty and QMessageBox.question(
            self, "Quitter", "Modifications non enregistrées. Quitter quand même ?"
        ) != QMessageBox.StandardButton.Yes:
            event.ignore()
            return
        event.accept()


def main() -> int:
    app = QApplication([])
    app.setApplicationName(med.APP_NAME)
    app.setWindowIcon(application_icon())
    window = MainWindow()
    window.show()
    return app.exec()
