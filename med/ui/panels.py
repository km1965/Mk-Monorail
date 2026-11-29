"""Panneaux de l'interface MED (arborescence, tableau de bord, proprietes)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from med.core.enums import (
    AnchorType,
    BracketType,
    ConcreteStandard,
    MonorailType,
    VerificationStatus,
)
from med.core.models import Bracket, Geometry, MonorailProject, Support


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
    """Panneau droit : proprietes contextuelles de l'element selectionne.

    Le panneau n'est reconstruit que sur changement de selection ou de projet.
    Les modifications de valeurs sont appliquees au projet des qu'elles sont
    validees, sans detruire le widget utilise par l'utilisateur.
    """

    dataChanged = Signal()
    layoutChanged = Signal()
    inputError = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self._container = QWidget()
        self.setWidget(self._container)
        self._layout = QVBoxLayout(self._container)
        self._setters: list[tuple[Callable[[], Any], Callable[[Any], None], list[bool]]] = []
        self._category = ""

    def _register(
        self,
        getter: Callable[[], Any],
        setter: Callable[[Any], None],
        widget: Any,
        signal: Any,
        commit_signal: Any | None = None,
    ) -> None:
        """Applique une valeur seulement si l'utilisateur l'a reellement modifiee."""
        changed = [False]

        def _mark(*_args: Any) -> None:
            changed[0] = True

        signal.connect(_mark)
        # Les listes deroulantes n'ont pas de signal "fin d'edition" : leur
        # propre signal de changement sert aussi de validation. Le lambda
        # absorbe les arguments des signaux (int, str, bool, float...).
        (commit_signal or signal).connect(lambda *_: self.dataChanged.emit())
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
        default: float = 0.0, read_only: bool = False,
    ) -> None:
        spin = QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(decimals)
        spin.setSuffix(f" {suffix}" if suffix else "")
        # Sans suivi clavier, valueChanged n'est emis qu' apres validation
        # (Entree/perte de focus) ou lors d'un clic sur les fleches.
        spin.setKeyboardTracking(False)
        spin.setValue(float(value if value is not None else default))
        spin.setReadOnly(read_only)
        if read_only:
            spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        form.addRow(label, spin)
        self._register(lambda: spin.value(), lambda v: setter(float(v)), spin, spin.valueChanged)

    def _add_text(self, form: QFormLayout, label: str, value: str, setter: Callable[[str], None]) -> None:
        edit = QLineEdit(str(value))
        form.addRow(label, edit)
        self._register(
            lambda: edit.text(), lambda v: setter(str(v)), edit, edit.textChanged,
            commit_signal=edit.editingFinished,
        )

    def _add_optional_number(
        self, form: QFormLayout, label: str, value: float | None,
        setter: Callable[[float | None], None], suffix: str = "",
    ) -> None:
        """Champ numerique facultatif : une saisie vide vaut 'non renseigne'."""
        edit = QLineEdit("" if value is None else f"{value:g}")
        edit.setPlaceholderText("Non renseigné")
        form.addRow(label, edit)

        def _getter() -> float | None:
            text = edit.text().strip().replace(",", ".")
            if not text:
                return None
            try:
                return float(text)
            except ValueError:
                return None

        self._register(
            _getter, lambda v: setter(None if v is None else float(v)), edit, edit.textChanged,
            commit_signal=edit.editingFinished,
        )

    def _add_bool(self, form: QFormLayout, label: str, value: bool, setter: Callable[[bool], None]) -> None:
        box = QCheckBox()
        box.setChecked(bool(value))
        form.addRow(label, box)
        self._register(
            lambda: box.isChecked(), lambda v: setter(bool(v)), box, box.toggled,
        )

    @staticmethod
    def _sync_supports(geometry: Geometry) -> None:
        """Garde les appuis coherents avec la liste des travees (donnees, pas calcul)."""
        supports: list[Support] = []
        x = 0.0
        for index in range(len(geometry.spans_m) + 1):
            supports.append(Support(index=index + 1, x_m=x))
            if index < len(geometry.spans_m):
                x += geometry.spans_m[index]
        geometry.supports = supports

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
            self._add_text(form, "Date", project.metadata.date, lambda v: setattr(project.metadata, "date", v))
            self._add_text(form, "Version", project.metadata.version, lambda v: setattr(project.metadata, "version", v))
            notes = NotesEdit(project.notes)
            form.addRow("Notes", notes)
            self._register(
                lambda: notes.toPlainText(),
                lambda v: setattr(project, "notes", str(v)),
                notes,
                notes.textChanged,
                commit_signal=notes.editingFinished,
            )
        elif category == "geometrie":
            geometry = project.geometry
            monorail_type = QComboBox()
            monorail_type.addItems([item.value for item in MonorailType])
            monorail_type.setCurrentText(geometry.monorail_type.value)
            form.addRow("Type de monorail", monorail_type)
            self._register(
                lambda: monorail_type.currentText(),
                lambda v: setattr(geometry, "monorail_type", MonorailType(v)),
                monorail_type,
                monorail_type.currentIndexChanged,
            )
            self._add_number(
                form, "Longueur totale [m]", geometry.total_length_m, lambda v: None,
                suffix="m", decimals=3, read_only=True,
            )
            for index, span in enumerate(geometry.spans_m):
                self._add_number(
                    form, f"Travée {index + 1} [m]", span,
                    lambda v, i=index: geometry.spans_m.__setitem__(i, v),
                    minimum=0.1, suffix="m", decimals=3,
                )
            span_widget = QWidget()
            span_layout = QHBoxLayout(span_widget)
            add_span = QPushButton("+ Travée")
            remove_span = QPushButton("− Travée")
            span_layout.addWidget(add_span)
            span_layout.addWidget(remove_span)
            span_layout.addStretch(1)
            form.addRow("Travées", span_widget)

            def _change_span_count(delta: int) -> None:
                self.collect()
                if delta > 0:
                    last = geometry.spans_m[-1] if geometry.spans_m else 6.0
                    geometry.spans_m.append(last)
                elif len(geometry.spans_m) > 1:
                    geometry.spans_m.pop()
                else:
                    return
                self._sync_supports(geometry)
                self.layoutChanged.emit()

            add_span.clicked.connect(lambda: _change_span_count(1))
            remove_span.clicked.connect(lambda: _change_span_count(-1))
            self._add_number(form, "Hauteur installation [m]", geometry.hauteur_installation_m,
                             lambda v: setattr(geometry, "hauteur_installation_m", v),
                             minimum=0.01, suffix="m", decimals=3)
            self._add_number(form, "Niveau poutre [m]", geometry.niveau_poutre_m,
                             lambda v: setattr(geometry, "niveau_poutre_m", v), minimum=0.01, suffix="m", decimals=3)
            self._add_bool(form, "Torsion bloquée aux appuis", geometry.torsion_restraintee_aux_appuis,
                           lambda v: setattr(geometry, "torsion_restraintee_aux_appuis", v))
            self._add_number(form, "Poteau largeur [mm]", geometry.poteau_largeur_mm,
                             lambda v: setattr(geometry, "poteau_largeur_mm", v), suffix="mm")
            self._add_number(form, "Poteau profondeur [mm]", geometry.poteau_profondeur_mm,
                             lambda v: setattr(geometry, "poteau_profondeur_mm", v), suffix="mm")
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
            self._add_text(form, "Source / référence catalogue", section.source,
                           lambda v: setattr(section, "source", v))
            self._add_bool(form, "Propriétés certifiées", section.verified,
                           lambda v: setattr(section, "verified", v))
            form.addRow(QLabel("La certification doit être justifiée par la source renseignée."))
        elif category == "charges":
            v, p, d = project.variable, project.permanent, project.dynamic
            for label, obj, attr in (
                ("Poids palan [kN]", v, "poids_palan_kN"),
                ("Poids chariot [kN]", v, "poids_chariot_kN"),
                ("Charge nominale [kN]", v, "charge_nominale_kN"),
                ("Charge réelle [kN]", v, "charge_reelle_kN"),
                ("Équipements fixes [kN]", p, "equipements_fixes_kN"),
                ("Accessoires [kN]", p, "accessoires_kN"),
                ("Autres charges [kN]", p, "autres_kN"),
            ):
                self._add_number(form, label, getattr(obj, attr), lambda value, o=obj, a=attr: setattr(o, a, value), decimals=3)
            for label, attr in (
                ("Coef. levage", "levage"),
                ("Coef. démarrage", "demarrage"),
                ("Coef. freinage", "freinage"),
                ("Coef. déplacement chariot", "deplacement_chariot"),
                ("Coef. transversal", "transversal"),
                ("Coef. longitudinal", "longitudinal"),
            ):
                self._add_optional_number(
                    form, label, getattr(d, attr),
                    lambda value, a=attr: setattr(d, a, value),
                )
            self._add_text(form, "Référence visa BCT", d.bct_reference,
                           lambda value: setattr(d, "bct_reference", value))
            positions = QLineEdit("; ".join(f"{x:g}" for x in v.positions_m))
            positions.setPlaceholderText("Ex. : 0; 3; 6")
            form.addRow("Positions du palan [m]", positions)

            def _positions() -> list[float]:
                values: list[float] = []
                for part in positions.text().split(";"):
                    text = part.strip().replace(",", ".")
                    if not text:
                        continue
                    try:
                        values.append(float(text))
                    except ValueError:
                        continue
                return values

            self._register(
                _positions, lambda value: setattr(v, "positions_m", list(value)),
                positions, positions.textChanged, commit_signal=positions.editingFinished,
            )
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
                self._add_number(sub, "psi0", rule.psi0, lambda v, r=rule: setattr(r, "psi0", v), decimals=2)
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
            self._add_optional_number(form, "Limite L/x", project.limits.deflection_span_ratio,
                                      lambda v: setattr(project.limits, "deflection_span_ratio", v))
            self._add_optional_number(form, "Limite absolue [mm]", project.limits.deflection_absolute_mm,
                                      lambda v: setattr(project.limits, "deflection_absolute_mm", v))
            self._add_text(form, "Source des limites", project.limits.source,
                           lambda v: setattr(project.limits, "source", v))
        elif category == "consoles":
            brackets = project.geometry.brackets
            for bracket in brackets:
                box = QGroupBox(bracket.id)
                sub = QFormLayout(box)
                bracket_type = QComboBox()
                bracket_type.addItems([item.value for item in BracketType])
                bracket_type.setCurrentText(bracket.type.value)
                sub.addRow("Type", bracket_type)
                self._register(
                    lambda b=bracket, w=bracket_type: w.currentText(),
                    lambda v, b=bracket: setattr(b, "type", BracketType(v)),
                    bracket_type, bracket_type.currentIndexChanged,
                )
                for label, attr in (("Saillie [mm]", "saillie_mm"), ("Hauteur [mm]", "hauteur_mm"),
                                    ("Largeur [mm]", "largeur_mm"), ("Platine [mm]", "epaisseur_platine_mm"),
                                    ("Ame [mm]", "epaisseur_ame_mm"), ("Distance charge [mm]", "distance_charge_mm")):
                    self._add_number(sub, label, getattr(bracket, attr), lambda v, b=bracket, a=attr: setattr(b, a, v), suffix="mm")
                self._add_number(sub, "Nombre de boulons", bracket.nombre_boulons,
                                 lambda v, b=bracket: setattr(b, "nombre_boulons", int(v)), decimals=0)
                self._add_optional_number(sub, "Diamètre boulon [mm]", bracket.diametre_boulon_mm,
                                          lambda v, b=bracket: setattr(b, "diametre_boulon_mm", v))
                self._add_text(sub, "Classe boulon", bracket.classe_boulon,
                               lambda v, b=bracket: setattr(b, "classe_boulon", v))
                self._layout.addWidget(box)
            bracket_widget = QWidget()
            bracket_layout = QHBoxLayout(bracket_widget)
            add_bracket = QPushButton("+ Console")
            remove_bracket = QPushButton("− Console")
            bracket_layout.addWidget(add_bracket)
            bracket_layout.addWidget(remove_bracket)
            bracket_layout.addStretch(1)
            form.addRow("Consoles", bracket_widget)

            def _change_bracket_count(delta: int) -> None:
                self.collect()
                if delta > 0:
                    index = len(brackets) + 1
                    template = brackets[0] if brackets else None
                    brackets.append(Bracket(
                        id=f"C{index}",
                        saillie_mm=template.saillie_mm if template else 300.0,
                        hauteur_mm=template.hauteur_mm if template else 300.0,
                        largeur_mm=template.largeur_mm if template else 200.0,
                        epaisseur_platine_mm=template.epaisseur_platine_mm if template else 20.0,
                        epaisseur_ame_mm=template.epaisseur_ame_mm if template else 12.0,
                        distance_charge_mm=template.distance_charge_mm if template else 250.0,
                        type=template.type if template else BracketType.SIMPLE,
                    ))
                elif brackets:
                    brackets.pop()
                else:
                    return
                self.layoutChanged.emit()

            add_bracket.clicked.connect(lambda: _change_bracket_count(1))
            remove_bracket.clicked.connect(lambda: _change_bracket_count(-1))
        elif category == "ancrages":
            a = project.anchorage
            anchor_type = QComboBox()
            anchor_type.addItems([item.value for item in AnchorType])
            anchor_type.setCurrentText(a.type.value)
            form.addRow("Type d'ancrage", anchor_type)
            self._register(
                lambda: anchor_type.currentText(),
                lambda v: setattr(a, "type", AnchorType(v)),
                anchor_type, anchor_type.currentIndexChanged,
            )
            self._add_number(form, "Nombre", a.nombre, lambda v: setattr(a, "nombre", int(v)), decimals=0)
            for label, attr in (
                ("Diamètre [mm]", "diametre_mm"),
                ("Profondeur [mm]", "profondeur_ancrage_mm"),
                ("Entaxe horizontal [mm]", "entraxe_horizontal_mm"),
                ("Entaxe vertical [mm]", "entraxe_vertical_mm"),
                ("Distance au bord [mm]", "distance_bord_mm"),
                ("Épaisseur platine [mm]", "platine_epaisseur_mm"),
            ):
                self._add_optional_number(
                    form, label, getattr(a, attr),
                    lambda v, name=attr: setattr(a, name, v),
                )
            self._add_text(form, "Référence fiche certifiée", a.certificate_reference,
                           lambda v: setattr(a, "certificate_reference", v))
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
            for label, attr, decimals in (
                ("Largeur [mm]", "largeur_mm", 0), ("Profondeur [mm]", "profondeur_mm", 0),
                ("Hauteur [m]", "hauteur_m", 2), ("Nombre de barres", "nombre_barres", 0),
                ("Diamètre barre [mm]", "diametre_barre_mm", 1), ("Cadre [mm]", "diametre_cadre_mm", 1),
                ("Espacement cadres [mm]", "espacement_cadres_mm", 0),
                ("N existant [kN]", "N_existant_kN", 2), ("M existant [kN*m]", "M_existant_kNm", 2),
                ("V existant [kN]", "V_existant_kN", 2),
            ):
                self._add_number(
                    form, label, getattr(col, attr),
                    lambda v, c=col, a=attr: setattr(c, a, int(v) if a == "nombre_barres" else v),
                    decimals=decimals,
                )
        else:
            form.addRow(QLabel("Sélectionnez un élément dans l'arborescence."))

        self._layout.addStretch(1)

    def collect(self) -> None:
        """Applique au projet uniquement les champs reellement modifies."""
        errors: list[str] = []
        for getter, setter, changed in self._setters:
            if not changed[0]:
                continue
            try:
                setter(getter())
            except Exception as exc:  # noqa: BLE001 - saisie utilisateur a signaler
                errors.append(str(exc))
            finally:
                changed[0] = False
        for message in errors[:3]:
            self.inputError.emit(message)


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


class VerificationDialog(QDialog):
    """Fiche detaillee d'une verification : formule, substitution, critere, intrants."""

    def __init__(self, verification: Any, report: Any | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Fiche de vérification — {verification.name}")
        self.resize(760, 600)
        layout = QVBoxLayout(self)

        header = QFormLayout()
        header.addRow("Vérification", QLabel(verification.name))
        status = QLabel(verification.status.value)
        color = {
            VerificationStatus.CONFORME.value: "#2e7d32",
            VerificationStatus.NON_CONFORME.value: "#c62828",
        }.get(verification.status.value, "#ef6c00")
        status.setStyleSheet(f"color: {color}; font-weight: bold;")
        header.addRow("Statut", status)
        header.addRow("Référence", QLabel(verification.reference or "—"))
        result = "—" if verification.result is None else f"{verification.result:.4f} {verification.result_unit}".strip()
        header.addRow("Résultat", QLabel(result))
        header.addRow("Critère", QLabel(verification.criterion or "—"))
        utilisation = "—" if verification.utilisation is None else f"{verification.utilisation:.3f}"
        header.addRow("Taux d'utilisation", QLabel(utilisation))
        layout.addLayout(header)

        for title, text in (
            ("Formule", verification.formula),
            ("Substitution", verification.substitution),
        ):
            layout.addWidget(QLabel(title))
            view = QPlainTextEdit(str(text or "—"))
            view.setReadOnly(True)
            view.setMaximumHeight(90)
            layout.addWidget(view)

        inputs = verification.inputs or {}
        layout.addWidget(QLabel("Intrants utilisés"))
        table = QTableWidget(len(inputs), 2)
        table.setHorizontalHeaderLabels(["Grandeur", "Valeur"])
        for row, (key, value) in enumerate(inputs.items()):
            table.setItem(row, 0, QTableWidgetItem(str(key)))
            table.setItem(row, 1, QTableWidgetItem(str(value)))
        table.resizeColumnsToContents()
        layout.addWidget(table)

        if verification.message:
            label = QLabel(verification.message)
            label.setWordWrap(True)
            layout.addWidget(label)
        if report is not None:
            digest = QLabel(f"Empreinte projet : {getattr(report, 'project_digest', '') or '—'}")
            digest.setStyleSheet("color: #555555;")
            layout.addWidget(digest)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        layout.addWidget(buttons)
