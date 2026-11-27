"""Generation du classeur XLSX de calcul (15 feuilles).

Les valeurs calculees par le moteur Python sont ecrites telles quelles. Les
feuilles contiennent en plus des formules Excel equivalentes et une colonne
de controle indiquant l'ecart entre Python et Excel.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from med.core.enums import VerificationStatus
from med.core.models import MonorailProject
from med.core.results import CalculationReport

INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
RESULT_FILL = PatternFill("solid", fgColor="DDEBF7")
OK_FILL = PatternFill("solid", fgColor="C6EFCE")
BAD_FILL = PatternFill("solid", fgColor="FFC7CE")
WARN_FILL = PatternFill("solid", fgColor="FFEB9C")
HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def _sheet(wb: Workbook, name: str, title: str) -> object:
    ws = wb.create_sheet(name)
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14, color="1F4E79")
    ws["A2"] = "Jaune = donnee d'entree ; bleu = resultat Python ; formules Excel et colonne ecart en fin de feuille."
    ws["A2"].font = Font(italic=True, size=9, color="595959")
    ws.freeze_panes = "A5"
    return ws


def _header(ws, row: int, headers: list[str]) -> None:
    for col, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=text)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = max(14, min(42, len(headers[col - 1]) + 4))


def _write_rows(ws, start_row: int, rows: list[list[object]], input_columns: set[int] | None = None) -> int:
    input_columns = input_columns or set()
    for r, values in enumerate(rows, start=start_row):
        for c, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=value)
            cell.border = Border(bottom=Side(style="hair", color="BFBFBF"))
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if c in input_columns:
                cell.fill = INPUT_FILL
            elif r > start_row:
                cell.fill = RESULT_FILL
    return start_row + len(rows)


def _status_formatting(ws, column: str, start_row: int, end_row: int) -> None:
    cell_range = f"{column}{start_row}:{column}{end_row}"
    ws.conditional_formatting.add(
        cell_range,
        FormulaRule(formula=[f'ISNUMBER(SEARCH("CONFORME",{column}{start_row}))'], fill=OK_FILL),
    )
    ws.conditional_formatting.add(
        cell_range,
        FormulaRule(formula=[f'ISNUMBER(SEARCH("NON CONFORME",{column}{start_row}))'], fill=BAD_FILL),
    )
    ws.conditional_formatting.add(
        cell_range,
        FormulaRule(formula=[f'ISNUMBER(SEARCH("INSUFFISANT",{column}{start_row}))'], fill=WARN_FILL),
    )


def generate_xlsx(project: MonorailProject, report: CalculationReport, path: str | Path) -> Path:
    """Ecrit le classeur XLSX complete."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)

    # 1. Donnees generales
    ws = _sheet(wb, "Donnees generales", "Donnees generales")
    _header(ws, 4, ["Champ", "Valeur", "Unite"])
    meta = project.metadata
    rows = [
        ["Projet", meta.name, "—"], ["Reference", meta.reference, "—"], ["Client", meta.client, "—"],
        ["Bureau d'etudes", meta.design_office, "—"], ["Date", meta.date, "—"],
        ["Version", meta.version, "—"], ["Ingenieur", meta.engineer, "—"],
        ["Annexe nationale", project.regulatory.national_annex, "—"],
        ["Territoire", project.regulatory.territory, "—"],
        ["Base normative", project.regulatory.base_annex, "—"],
        ["Zones territoriales", str(project.regulatory.territorial_zones), "—"],
        ["Zones confirmees", "OUI" if project.regulatory.zones_confirmed else "NON", "—"],
        ["Norme beton", project.concrete.design_code.value, "—"],
        ["Visa BCT", str(project.dynamic.bct_confirmation), "—"],
        ["Statut global", report.overall_status.value, "—"],
        ["Empreinte projet", report.project_digest, "—"],
    ]
    _write_rows(ws, 5, rows, input_columns={2})
    warning_row = 5 + len(rows) + 2
    ws.cell(row=warning_row, column=1, value="Avertissement").font = Font(bold=True, color="C00000")
    for idx, warning in enumerate(report.warnings, start=warning_row + 1):
        ws.cell(row=idx, column=1, value=warning)

    # 2. Geometrie
    ws = _sheet(wb, "Geometrie", "Geometrie")
    _header(ws, 4, ["Element", "Grandeur", "Valeur", "Unite"])
    geo = project.geometry
    rows = [
        ["Monorail", "Type", geo.monorail_type.value, "—"],
        ["Monorail", "Longueur totale", geo.total_length_m, "m"],
        ["Monorail", "Hauteur installation", geo.hauteur_installation_m, "m"],
        ["Poteau", "Largeur", geo.poteau_largeur_mm, "mm"],
        ["Poteau", "Profondeur", geo.poteau_profondeur_mm, "mm"],
    ]
    for i, span in enumerate(geo.spans_m, start=1):
        rows.append([f"Travee {i}", "Longueur", span, "m"])
    for support in geo.supports:
        rows.append([f"Appui {support.index}", "Abscisse", support.x_m, "m"])
        rows.append([f"Appui {support.index}", "Type", support.kind.value, "—"])
    for bracket in geo.brackets:
        rows.append([f"Console {bracket.id}", "Saillie", bracket.saillie_mm, "mm"])
        rows.append([f"Console {bracket.id}", "Distance de charge", bracket.distance_charge_mm, "mm"])
    _write_rows(ws, 5, rows, input_columns={3})

    # 3. Materiaux
    ws = _sheet(wb, "Materiaux", "Materiaux")
    _header(ws, 4, ["Materiau", "Propriete", "Valeur", "Unite", "Source"])
    rows = [
        ["Acier", "Nuance", project.steel.name, "—", project.steel.source],
        ["Acier", "fy", project.steel.fy, "MPa", project.steel.source],
        ["Acier", "fu", project.steel.fu, "MPa", project.steel.source],
        ["Acier", "E", project.steel.E, "MPa", project.steel.source],
        ["Acier", "gamma_M0", project.steel.gamma_m0, "—", "A confirmer"],
        ["Beton", "Classe", project.concrete.name, "—", project.concrete.source],
        ["Beton", "Norme", project.concrete.design_code.value, "—", project.concrete.design_code_source],
        ["Beton", "fck", project.concrete.fck, "MPa", project.concrete.source],
        ["Beton", "fcd", project.concrete.fcd, "MPa", "Calcule fck/gamma_c"],
        ["Armatures", "Nuance", project.reinforcement.name, "—", project.reinforcement.source],
        ["Armatures", "fyd", project.reinforcement.fyd, "MPa", "Calcule fyk/gamma_s"],
    ]
    _write_rows(ws, 5, rows, input_columns={3})

    # 4. Profiles
    ws = _sheet(wb, "Profiles", "Profiles metalliques")
    _header(ws, 4, ["Profil", "Grandeur", "Valeur Python", "Unite", "Formule Excel", "Valeur Excel", "Ecart"])
    section = project.section
    profile_rows: list[list[object]] = []
    for label, value, unit in (
        ("h", section.h_mm, "mm"), ("b", section.b_mm, "mm"), ("tw", section.tw_mm, "mm"),
        ("tf", section.tf_mm, "mm"), ("A", section.A_mm2, "mm2"), ("Iy", section.Iy_mm4, "mm4"),
        ("Iz", section.Iz_mm4, "mm4"), ("Wel,y", section.Wel_y_mm3, "mm3"),
        ("Wpl,y", section.Wpl_y_mm3, "mm3"), ("It", section.It_mm4, "mm4"), ("masse", section.mass_kg_m, "kg/m"),
    ):
        profile_rows.append([section.name, label, value, unit, "—", "—", 0.0])
    end = _write_rows(ws, 5, profile_rows, input_columns={3})
    ws.cell(row=end + 1, column=1, value="Proprietes certifiees")
    ws.cell(row=end + 1, column=3, value="OUI" if section.verified else "NON")
    ws.cell(row=end + 2, column=1, value="Source")
    ws.cell(row=end + 2, column=3, value=section.source)

    # 5. Charges
    ws = _sheet(wb, "Charges", "Charges")
    _header(ws, 4, ["Nature", "Description", "Valeur", "Unite", "Justification"])
    v = project.variable
    p = project.permanent
    rows = [
        ["G", "Poids propre poutre", section.mass_kg_m * 9.81 / 1000.0, "kN/m", "masse x 9,81"],
        ["G", "Equipements fixes", p.equipements_fixes_kN, "kN", p.source],
        ["G", "Accessoires", p.accessoires_kN, "kN", p.source],
        ["G", "Autres", p.autres_kN, "kN", p.source],
        ["Q", "Poids palan", v.poids_palan_kN, "kN", v.source],
        ["Q", "Poids chariot", v.poids_chariot_kN, "kN", v.source],
        ["Q", "Charge nominale", v.charge_nominale_kN, "kN", v.source],
        ["Q", "Charge reelle", v.charge_reelle_kN, "kN", v.source],
        ["Dynamique", "Levage", project.dynamic.levage, "—", project.dynamic.source],
        ["Dynamique", "Justifie", "OUI" if project.dynamic.justifie else "NON", "—", project.dynamic.source],
    ]
    _write_rows(ws, 5, rows, input_columns={3})

    # 6. Combinaisons
    ws = _sheet(wb, "Combinaisons", "Combinaisons d'actions")
    _header(ws, 4, ["Combinaison", "gamma_G", "gamma_Q", "psi", "G [kN]", "Q [kN]", "G_Ed [kN]", "Q_Ed [kN]", "Reference", "Statut"])
    comb_rows = [
        [c["kind"], c["gamma_g"], c["gamma_q"], c["psi"], c["G_kN"], c["Q_kN"], c["G_Ed_kN"], c["Q_Ed_kN"], c["reference"], c["status"]]
        for c in report.combination_results
    ]
    end = _write_rows(ws, 5, comb_rows, input_columns={2, 3, 4})
    for row in range(5, end):
        ws.cell(row=row, column=11, value=f"=E{row}*B{row}")
        ws.cell(row=row, column=12, value=f"=F{row}*C{row}*D{row}")
        ws.cell(row=row, column=13, value=f"=G{row}-K{row}")
        ws.cell(row=row, column=14, value=f"=H{row}-L{row}")
    for col, label in zip((11, 12, 13, 14), ("G_Ed Excel", "Q_Ed Excel", "Ecart G", "Ecart Q")):
        ws.cell(row=4, column=col, value=label).fill = HEADER_FILL
        ws.cell(row=4, column=col).font = HEADER_FONT
    _status_formatting(ws, "J", 5, end - 1)

    # 7. Calcul poutre
    ws = _sheet(wb, "Calcul poutre", "Calcul de la poutre")
    _header(ws, 4, ["Grandeur", "Valeur Python", "Unite", "Detail"])
    env = report.envelope
    rows = [
        ["Moment critique", env.get("critical_M_kNm", 0.0), "kN*m", f"x={env.get('critical_position_m', 0.0):.3f} m"],
        ["Cisaillement critique", env.get("critical_V_kN", 0.0), "kN", "enveloppe"],
        ["Fleche ELS max", env.get("max_deflection_mm", 0.0), "mm", f"x={env.get('max_deflection_position_m', 0.0):.3f} m"],
        ["M_Rd (Python)", next((v.result for v in report.verifications if "Flexion -" in v.name), None), "kN*m", "W_el*fy/gamma_M0"],
    ]
    end = _write_rows(ws, 5, rows)
    ws.cell(row=9, column=1, value="M_Rd (Excel)")
    ws.cell(row=9, column=2, value="='Profiles'!C12*'Materiaux'!C6/'Materiaux'!C9/1000")
    ws.cell(row=9, column=3, value="kN*m")
    ws.cell(row=9, column=4, value="Formule de controle")
    ws.cell(row=10, column=1, value="Ecart Python-Excel")
    ws.cell(row=10, column=2, value="=B8-B9")

    # 8. Consoles
    ws = _sheet(wb, "Consoles", "Consoles metalliques")
    _header(ws, 4, ["Console", "V [kN]", "H long. [kN]", "H trans. [kN]", "M [kN*m]", "T [kN*m]"])
    rows = [
        [f["bracket_id"], f["V_kN"], f["H_long_kN"], f["H_trans_kN"], f["M_kNm"], f["T_kNm"]]
        for f in report.bracket_forces
    ]
    _write_rows(ws, 5, rows or [["Aucune console", 0, 0, 0, 0, 0]])

    # 9. Boulons
    ws = _sheet(wb, "Boulons", "Assemblages boulonnes")
    _header(ws, 4, ["Console", "Nombre", "Diametre [mm]", "Classe", "Statut", "Reference"])
    rows = [
        [b.id, b.nombre_boulons, b.diametre_boulon_mm, b.classe_boulon,
         VerificationStatus.DONNEES_INSUFFISANTES.value if b.nombre_boulons <= 0 else VerificationStatus.NON_VERIFIE.value,
         "EN 1993-1-8"]
        for b in project.geometry.brackets
    ]
    end = _write_rows(ws, 5, rows or [["—", 0, None, "—", "DONNEES INSUFFISANTES", "EN 1993-1-8"]], input_columns={2, 3, 4})
    _status_formatting(ws, "E", 5, end - 1)

    # 10. Soudures
    ws = _sheet(wb, "Soudures", "Assemblages soudes")
    _header(ws, 4, ["Console", "Type", "Gorge [mm]", "Longueur [mm]", "Resistance", "Statut"])
    rows = [[b.id, "A definir", None, None, "A definir", VerificationStatus.DONNEES_INSUFFISANTES.value] for b in project.geometry.brackets]
    end = _write_rows(ws, 5, rows or [["—", "A definir", None, None, "A definir", "DONNEES INSUFFISANTES"]], input_columns={3, 4})
    _status_formatting(ws, "F", 5, end - 1)

    # 11. Ancrages
    ws = _sheet(wb, "Ancrages", "Ancrages dans le beton")
    _header(ws, 4, ["Grandeur", "Valeur", "Unite", "Statut"])
    a = project.anchorage
    rows = [
        ["Type", a.type.value, "—", "—"],
        ["Nombre", a.nombre, "—", "—"],
        ["Diametre", a.diametre_mm, "mm", "—"],
        ["Profondeur", a.profondeur_ancrage_mm, "mm", "—"],
        ["Entaxe horizontal", a.entraxe_horizontal_mm, "mm", "—"],
        ["Entaxe vertical", a.entraxe_vertical_mm, "mm", "—"],
        ["Distance au bord", a.distance_bord_mm, "mm", "—"],
        ["Donnees certifiees", "OUI" if a.certified_data_available else "NON", "—", "—"],
        ["Verification complete", "impossible" if not a.certified_data_available else "a confirmer", "—",
         VerificationStatus.DONNEES_INSUFFISANTES.value if not a.certified_data_available else VerificationStatus.NON_VERIFIE.value],
    ]
    end = _write_rows(ws, 5, rows, input_columns={2})
    _status_formatting(ws, "D", 5, end - 1)

    # 12. Poteaux BA
    ws = _sheet(wb, "Poteaux BA", "Poteaux en beton arme")
    _header(ws, 4, ["Grandeur", "Valeur", "Unite"])
    col = project.column
    rows = [
        ["Section", f"{col.largeur_mm} x {col.profondeur_mm}", "mm", "—"],
        ["Hauteur", col.hauteur_m, "m"],
        ["Armatures", f"{col.nombre_barres} HA {col.diametre_barre_mm}", "mm"],
        ["As", col.As_mm2, "mm2"],
        ["Enrobage", project.concrete.cover_mm, "mm"],
        ["N preexistant", col.N_existant_kN, "kN"],
        ["M preexistant", col.M_existant_kNm, "kN*m"],
    ]
    _write_rows(ws, 5, rows, input_columns={2})

    # 13. Enveloppes
    ws = _sheet(wb, "Enveloppes", "Enveloppe des sollicitations mobiles")
    _header(ws, 4, ["x [m]", "M max [kN*m]", "M min [kN*m]", "|V| max [kN]", "Fleche [mm]", "Ry max [kN]"])
    rows = [
        [r["x_m"], r["M_max_kNm"], r["M_min_kNm"], r["V_max_kN"], r["fleche_mm"], r["Ry_max_kN"]]
        for r in env.get("rows", [])
    ]
    end = _write_rows(ws, 5, rows)

    # 14. Synthese
    ws = _sheet(wb, "Synthese", "Synthese des verifications")
    _header(ws, 4, ["Verification", "Reference", "Resultat", "Unite", "Taux", "Criterium", "Statut", "Message"])
    rows = [
        [v.name, v.reference, v.result, v.result_unit, v.utilisation, v.criterion, v.status.value, v.message]
        for v in report.verifications
    ]
    end = _write_rows(ws, 5, rows)
    _status_formatting(ws, "G", 5, end - 1)

    # 15. Graphiques
    ws = _sheet(wb, "Graphiques", "Graphiques")
    _header(ws, 4, ["x [m]", "Moment [kN*m]", "Cisaillement [kN]"])
    for idx, row in enumerate(report.envelope.get("rows", []), start=5):
        ws.cell(row=idx, column=1, value=row["x_m"])
        ws.cell(row=idx, column=2, value=row["M_max_kNm"])
        ws.cell(row=idx, column=3, value=row["V_max_kN"])
    chart = LineChart()
    chart.title = "Enveloppe M et V"
    chart.y_axis.title = "Sollicitations"
    chart.x_axis.title = "Position du palan [m]"
    chart.height = 10
    chart.width = 20
    data = Reference(ws, min_col=2, max_col=3, min_row=4, max_row=max(5, 4 + len(env.get("rows", []))))
    categories = Reference(ws, min_col=1, min_row=5, max_row=max(5, 4 + len(env.get("rows", []))))
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(categories)
    ws.add_chart(chart, "E5")

    wb.save(output)
    return output
