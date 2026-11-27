"""Panneaux de l'interface MED (arborescence, tableau de bord, proprietes)."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from med.core.enums import ConcreteStandard, VerificationStatus
from med.core.models import MonorailProject


class NotesEdit(QPlainTextEdit):
    """Zone de texte qui notifie la fin d'edition (perte de focus)."""

    editingFinished = Signal()

    def focusOutEvent(self, event: object) -> None:
        super().focusOutEvent(event)
        self.editingFinished.emit()


class TreePanel(QTreeWidget):
    """Arborescence des elements du projet."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setHeaderLabel("Elements du projet")
        self.setAlternatingRowColors(True)
        self._items: dict[str, QTreeWidgetItem] = {}
        categories = [
            ("projet", "Projet", None),
            ("geometrie", "Geometrie", "projet"),
            ("materiaux", "Materiaux", "projet"),
            ("profil", "Profile metallique", "projet"),
            ("charges", "Charges", "projet"),
            ("combinaisons", "Combinaisons", "projet"),
            ("consoles", "Consoles", "projet"),
            ("ancrages", "Ancrages", "projet"),
            ("poteau", "Poteau BA", "projet"),
            ("resultats", "Resultats", None),
        ]
        for key, label, parent_key in categories:
            item = QTreeWidgetItem([label])
            item.setData(0, int(Qt.ItemDataRole.UserRole), key)
            self._items[key] = item
            if parent_key:
                self._items[parent_key].addChild(item)
            else:
                self.addTopLevelItem(item)
        self.expandAll()
        self.setCurrentItem(self._items["projet"])

    def current_key(self) -> str:
        item = self.currentItem()
        if item is None:
            return "projet"
        return str(item.data(0, int(Qt.ItemDataRole.UserRole)) or "projet")

    def select(self, key: str) -> None:
        if key in self._items:
            self.setCurrentItem(self._items[key])


class DashboardWidget(QWidget):
    """Tableau de bord du projet et de l'etat des verifications."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.labels: dict[str, QLabel] = {}
        layout = QFormLayout(self)
        for key, text in (
            ("name", "Nom du projet"),
            ("type", "Type de monorail"),
            ("spans", "Nombre de travées"),
            ("brackets", "Nombre de consoles"),
            ("section", "Profilé métallique"),
            ("load", "Charge maximale de levage"),
            ("steel", "Matériau acier"),
            ("concrete", "Classe de béton"),
            ("status", "État général des vérifications"),
        ):
            label = QLabel("—")
            label.setWordWrap(True)
            self.labels[key] = label
            layout.addRow(text, label)
        layout.addRow(QLabel("Les résultats doivent être validés par un ingenieur structure."))

    def update(self, project: MonorailProject, report: Any | None = None) -> None:
        self.labels["name"].setText(project.metadata.name)
        self.labels["type"].setText(project.geometry.monorail_type.value)
        self.labels["spans"].setText(str(len(project.geometry.spans_m)))
        self.labels["brackets"].setText(str(len(project.geometry.brackets)))
        self.labels["section"].setText(project.section.name)
        self.labels["load"].setText(
            f"{max(project.variable.charge_nominale_kN, project.variable.charge_reelle_kN):.2f} kN"
        )
        self.labels["steel"].setText(project.steel.name)
        self.labels["concrete"].setText(project.concrete.name)
        status = report.overall_status.value if report is not None else "Non calculé"
        self.labels["status"].setText(status)
        color = {
            VerificationStatus.CONFORME.value: "#2e7d32",
            VerificationStatus.NON_CONFORME.value: "#c62828",
            VerificationStatus.NON_VERIFIE.value: "#ef6c00",
            VerificationStatus.DONNEES_INSUFFISANTES.value: "#ef6c00",
        }.get(status, "#555555")
        self.labels["status"].setStyleSheet(f"color: {color}; font-weight: bold;")


class PropertyPanel(QScrollArea):
    """Panneau droit : proprietes contextuelles de l'element selectionne."""

    dataChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._container = QWidget()
        self.setWidget(self._container)
        self._layout = QVBoxLayout(self._container)
        self._setters: list[tuple[Callable[[], Any], Callable[[Any], None], list[bool]]] = []
        self._category = ""

    def _register(self, getter: Callable[[], Any], setter: Callable[[Any], None], widget: Any, signal: Any) -> None:
        """N'applique une valeur que si l'utilisateur l'a reellement modifiee."""
        changed = [False]

        def _mark(*_args: Any) -> None:
            changed[0] = True

        signal.connect(_mark)
        self._setters.append((getter, setter, changed))

    def _clear(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._setters.clear()

    def _add_number(
        self, form: QFormLayout, label: str, value: float | None, setter: Callable[[float], None],
        minimum: float = 0.0, maximum: float = 1.0e9, decimals: int = 2, suffix: str = "",
        default: float = 0.0,
    ) -> None:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setSuffix(f" {suffix}" if suffix else "")
        spin.setValue(float(value if value is not None else default))
        spin.editingFinished.connect(self.dataChanged.emit)
        form.addRow(label, spin)
        self._register(lambda: spin.value(), lambda v: setter(float(v)), spin, spin.valueChanged)

    def _add_text(self, form: QFormLayout, label: str, value: str, setter: Callable[[str], None]) -> None:
        edit = QLineEdit(str(value))
        edit.editingFinished.connect(self.dataChanged.emit)
        form.addRow(label, edit)
        self._register(lambda: edit.text(), lambda v: setter(str(v)), edit, edit.textChanged)

    def set_project(self, project: MonorailProject, category: str) -> None:
        self._clear()
        self._category = category
        group = QGroupBox(f"Proprietes : {category}")
        form = QFormLayout(group)
        self._layout.addWidget(group)

        if category == "projet":
            self._add_text(form, "Nom", project.metadata.name, lambda v: setattr(project.metadata, "name", v))
            self._add_text(form, "Référence", project.metadata.reference, lambda v: setattr(project.metadata, "reference", v))
            self._add_text(form, "Client", project.metadata.client, lambda v: setattr(project.metadata, "client", v))
            self._add_text(form, "Bureau d'études", project.metadata.design_office, lambda v: setattr(project.metadata, "design_office", v))
            self._add_text(form, "Ingénieur", project.metadata.engineer, lambda v: setattr(project.metadata, "engineer", v))
            notes = NotesEdit(project.notes)
            notes.editingFinished.connect(self.dataChanged.emit)
            form.addRow("Notes", notes)
            self._register(
                lambda: notes.toPlainText(),
                lambda v: setattr(project, "notes", str(v)),
                notes,
                notes.textChanged,
            )
        elif category == "geometrie":
            self._add_number(form, "Longueur totale [m]", project.geometry.total_length_m, lambda v: None, suffix="m")
            self._add_number(form, "Travée 1 [m]", project.geometry.spans_m[0] if project.geometry.spans_m else 0.0,
                             lambda v: project.geometry.spans_m.__setitem__(0, v), minimum=0.1, suffix="m")
            self._add_number(form, "Niveau poutre [m]", project.geometry.niveau_poutre_m,
                             lambda v: setattr(project.geometry, "niveau_poutre_m", v), suffix="m")
            self._add_number(form, "Poteau largeur [mm]", project.geometry.poteau_largeur_mm,
                             lambda v: setattr(project.geometry, "poteau_largeur_mm", v), suffix="mm")
            self._add_number(form, "Poteau profondeur [mm]", project.geometry.poteau_profondeur_mm,
                             lambda v: setattr(project.geometry, "poteau_profondeur_mm", v), suffix="mm")
        elif category == "materiaux":
            self._add_number(form, "fy acier [MPa]", project.steel.fy, lambda v: setattr(project.steel, "fy", v), suffix="MPa")
            self._add_number(form, "E acier [MPa]", project.steel.E, lambda v: setattr(project.steel, "E", v), suffix="MPa")
            self._add_number(form, "fck béton [MPa]", project.concrete.fck, lambda v: setattr(project.concrete, "fck", v), suffix="MPa")
            self._add_number(form, "Enrobage [mm]", project.concrete.cover_mm,
                             lambda v: setattr(project.concrete, "cover_mm", v), suffix="mm")
            cracked = QComboBox()
            cracked.addItems(["Béton fissuré", "Béton non fissuré"])
            cracked.setCurrentIndex(0 if project.concrete.cracked else 1)
            form.addRow("État du béton", cracked)
            self._register(
                lambda: cracked.currentIndex(),
                lambda v: setattr(project.concrete, "cracked", v == 0),
                cracked,
                cracked.currentIndexChanged,
            )
            code = QComboBox()
            code.addItems([item.value for item in ConcreteStandard])
            code.setCurrentText(project.concrete.design_code.value)
            form.addRow("Norme du béton", code)
            self._register(
                lambda: code.currentText(),
                lambda v: setattr(project.concrete, "design_code", ConcreteStandard(v)),
                code,
                code.currentIndexChanged,
            )
        elif category == "profil":
            section = project.section
            for label, attr in (("h [mm]", "h_mm"), ("b [mm]", "b_mm"), ("tw [mm]", "tw_mm"), ("tf [mm]", "tf_mm"),
                                ("A [mm2]", "A_mm2"), ("Iy [mm4]", "Iy_mm4"), ("Iz [mm4]", "Iz_mm4"),
                                ("Wel,y [mm3]", "Wel_y_mm3"), ("It [mm4]", "It_mm4"), ("masse [kg/m]", "mass_kg_m")):
                self._add_number(form, label, getattr(section, attr), lambda v, a=attr: setattr(section, a, v), suffix="")
            form.addRow("Source", QLabel(section.source))
            form.addRow("Certifié", QLabel("OUI" if section.verified else "NON"))
        elif category == "charges":
            v, p, d = project.variable, project.permanent, project.dynamic
            for label, obj, attr in (
                ("Poids palan [kN]", v, "poids_palan_kN"),
                ("Poids chariot [kN]", v, "poids_chariot_kN"),
                ("Charge nominale [kN]", v, "charge_nominale_kN"),
                ("Charge réelle [kN]", v, "charge_reelle_kN"),
                ("Équipements fixes [kN]", p, "equipements_fixes_kN"),
                ("Accessoires [kN]", p, "accessoires_kN"),
                ("Coef. levage", d, "levage"),
                ("Coef. transversal", d, "transversal"),
                ("Coef. longitudinal", d, "longitudinal"),
            ):
                self._add_number(form, label, getattr(obj, attr), lambda value, o=obj, a=attr: setattr(o, a, value), decimals=3, default=1.0)
            justified = QComboBox()
            justified.addItems(["Justifié", "Non justifié"])
            justified.setCurrentIndex(0 if d.justifie else 1)
            form.addRow("Coefficients dynamiques", justified)
            self._register(
                lambda: justified.currentIndex(),
                lambda v: setattr(d, "justifie", v == 0),
                justified,
                justified.currentIndexChanged,
            )
            bct = QComboBox()
            bct.addItems(["Visa BCT en attente", "Confirmé par le BCT", "Rejeté par le BCT"])
            bct.setCurrentIndex({None: 0, True: 1, False: 2}[d.bct_confirmation])
            form.addRow("Contrôle BCT", bct)
            self._register(
                lambda: bct.currentIndex(),
                lambda v: setattr(d, "bct_confirmation", {0: None, 1: True, 2: False}[v]),
                bct,
                bct.currentIndexChanged,
            )
        elif category == "combinaisons":
            for rule in project.regulatory.rules:
                box = QGroupBox(rule.kind.value.replace("ELU ", "").replace("ELS ", ""))
                sub = QFormLayout(box)
                self._add_number(sub, "gamma_G", rule.gamma_g, lambda v, r=rule: setattr(r, "gamma_g", v), decimals=2)
                self._add_number(sub, "gamma_Q", rule.gamma_q, lambda v, r=rule: setattr(r, "gamma_q", v), decimals=2)
                if rule.psi1 is not None:
                    self._add_number(sub, "psi1", rule.psi1, lambda v, r=rule: setattr(r, "psi1", v), decimals=2)
                if rule.psi2 is not None:
                    self._add_number(sub, "psi2", rule.psi2, lambda v, r=rule: setattr(r, "psi2", v), decimals=2)
                confirmed = QComboBox()
                confirmed.addItems(["Confirmés", "Non confirmés"])
                confirmed.setCurrentIndex(0 if rule.confirmed else 1)
                sub.addRow("Coefficients", confirmed)
                self._register(
                    lambda box=confirmed: box.currentIndex(),
                    lambda v, r=rule: setattr(r, "confirmed", v == 0),
                    confirmed,
                    confirmed.currentIndexChanged,
                )
                self._layout.addWidget(box)
            self._add_number(form, "Limite L/x", project.limits.deflection_span_ratio or 0.0,
                             lambda v: setattr(project.limits, "deflection_span_ratio", v or None), decimals=0)
        elif category == "consoles":
            for bracket in project.geometry.brackets:
                box = QGroupBox(bracket.id)
                sub = QFormLayout(box)
                for label, attr in (("Saillie [mm]", "saillie_mm"), ("Hauteur [mm]", "hauteur_mm"),
                                    ("Largeur [mm]", "largeur_mm"), ("Platine [mm]", "epaisseur_platine_mm"),
                                    ("Ame [mm]", "epaisseur_ame_mm"), ("Distance charge [mm]", "distance_charge_mm")):
                    self._add_number(sub, label, getattr(bracket, attr), lambda v, b=bracket, a=attr: setattr(b, a, v), suffix="mm")
                self._layout.addWidget(box)
        elif category == "ancrages":
            a = project.anchorage
            self._add_number(form, "Nombre", a.nombre, lambda v: setattr(a, "nombre", int(v)), decimals=0)
            self._add_number(form, "Diamètre [mm]", a.diametre_mm, lambda v: setattr(a, "diametre_mm", v), suffix="mm")
            self._add_number(form, "Profondeur [mm]", a.profondeur_ancrage_mm,
                             lambda v: setattr(a, "profondeur_ancrage_mm", v), suffix="mm")
            self._add_number(form, "Entaxe horizontal [mm]", a.entraxe_horizontal_mm,
                             lambda v: setattr(a, "entraxe_horizontal_mm", v), suffix="mm")
            self._add_number(form, "Entaxe vertical [mm]", a.entraxe_vertical_mm,
                             lambda v: setattr(a, "entraxe_vertical_mm", v), suffix="mm")
            self._add_number(form, "Distance au bord [mm]", a.distance_bord_mm,
                             lambda v: setattr(a, "distance_bord_mm", v), suffix="mm")
            certified = QComboBox()
            certified.addItems(["Données certifiées", "Données insuffisantes"])
            certified.setCurrentIndex(0 if a.certified_data_available else 1)
            form.addRow("Fiche technique", certified)
            self._register(
                lambda: certified.currentIndex(),
                lambda v: setattr(a, "certified_data_available", v == 0),
                certified,
                certified.currentIndexChanged,
            )
        elif category == "poteau":
            col = project.column
            for label, attr in (("Largeur [mm]", "largeur_mm"), ("Profondeur [mm]", "profondeur_mm"),
                                ("Hauteur [m]", "hauteur_m"), ("Nombre de barres", "nombre_barres"),
                                ("Diamètre barre [mm]", "diametre_barre_mm"), ("Cadre [mm]", "diametre_cadre_mm"),
                                ("Espacement cadres [mm]", "espacement_cadres_mm"),
                                ("N existant [kN]", "N_existant_kN"), ("M existant [kN*m]", "M_existant_kNm")):
                self._add_number(form, label, getattr(col, attr), lambda v, c=col, a=attr: setattr(c, a, v), decimals=0)
        else:
            form.addRow(QLabel("Sélectionnez un élément dans l'arborescence."))

        self._layout.addStretch(1)

    def collect(self) -> None:
        """Applique au projet uniquement les champs reellement modifies."""
        for getter, setter, changed in self._setters:
            if not changed[0]:
                continue
            try:
                setter(getter())
            except Exception:
                continue
            finally:
                changed[0] = False


class ResultsTable(QTableWidget):
    """Tableau synthetique des verifications."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setColumnCount(6)
        self.setHorizontalHeaderLabels(["Vérification", "Résultat", "Unité", "Taux", "Statut", "Référence"])
        self.setAlternatingRowColors(True)
        self.setWordWrap(True)

    def update(self, report: Any | None) -> None:
        self.setRowCount(0)
        if report is None:
            return
        for row, verification in enumerate(report.verifications):
            self.insertRow(row)
            values = [
                verification.name,
                "—" if verification.result is None else f"{verification.result:.3f}",
                verification.result_unit,
                "—" if verification.utilisation is None else f"{verification.utilisation:.3f}",
                verification.status.value,
                verification.reference,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 4:
                    color = {
                        VerificationStatus.CONFORME.value: "#2e7d32",
                        VerificationStatus.NON_CONFORME.value: "#c62828",
                    }.get(str(value), "#ef6c00")
                    item.setForeground(QColor(color))
                self.setItem(row, column, item)
        self.resizeColumnsToContents()
