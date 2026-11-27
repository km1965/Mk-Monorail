"""Generation de la note de calcul au format DOCX.

Le rapport contient les formules, substitutions, resultats, criteres et
statuts. Les images des diagrammes sont inserees depuis les figures
Matplotlib fournies par le module viz.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from matplotlib.figure import Figure

from med.core.codes import REFERENCE_REGISTRY
from med.core.enums import VerificationStatus
from med.core.models import MonorailProject
from med.core.results import CalculationReport

DISCLAIMER = (
    "Les resultats presentes dans cette note doivent etre valides par un ingenieur structure competant "
    "avant toute execution. Les verifications marquees NON VERIFIE ou DONNEES INSUFFISANTES ne constituent "
    "pas des justifications regulamentaires."
)


def _add_toc(document: Document) -> None:
    paragraph = document.add_paragraph()
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Mettre a jour le sommaire dans Word (clic droit -> Mettre a jour le champ)."
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, placeholder, end):
        run._r.append(element)


def _add_table(document: Document, headers: list[str], rows: list[list[str]], widths: list[float] | None = None) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for idx, header in enumerate(headers):
        table.rows[0].cells[idx].text = header
    for row in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row):
            cells[idx].text = str(value)
    if widths:
        for row in table.rows:
            for idx, width in enumerate(widths):
                row.cells[idx].width = Cm(width)
    document.add_paragraph()


def _add_figure(document: Document, figure: Figure, caption: str) -> None:
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
    buffer.seek(0)
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run().add_picture(buffer, width=Cm(16.0))
    caption_paragraph = document.add_paragraph(caption)
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_paragraph.runs[0].italic = True
    caption_paragraph.runs[0].font.size = Pt(8)


def _setup_styles(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    for section in document.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.0)
        header = section.header.paragraphs[0]
        header.text = "MONORAIL ENGINEERING DESIGN - MED"
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        footer = section.footer.paragraphs[0]
        footer.text = "Note de calcul - validation ingenieur requise"
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER


def generate_docx(
    project: MonorailProject,
    report: CalculationReport,
    path: str | Path,
    figures: dict[str, Figure] | None = None,
) -> Path:
    """Ecrit la note de calcul DOCX complete."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    document = Document()
    _setup_styles(document)

    # Page de garde
    for _ in range(4):
        document.add_paragraph()
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("NOTE DE CALCUL\nMONORAIL INDUSTRIEL")
    run.bold = True
    run.font.size = Pt(24)
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("MONORAIL ENGINEERING DESIGN - MED").bold = True
    document.add_paragraph()
    meta = project.metadata
    _add_table(
        document,
        ["Champ", "Valeur"],
        [
            ["Projet", meta.name],
            ["Reference", meta.reference],
            ["Client", meta.client],
            ["Bureau d'etudes", meta.design_office],
            ["Date", meta.date],
            ["Version du calcul", meta.version],
            ["Ingenieur", meta.engineer],
            ["Logiciel", "MED v0.1.0"],
            ["Statut general", report.overall_status.value],
        ],
        widths=[5.0, 11.0],
    )
    document.add_paragraph(DISCLAIMER).italic = True
    document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    document.add_heading("Sommaire", level=1)
    _add_toc(document)
    document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # Chapter 1
    document.add_heading("1. Presentation du projet", level=1)
    document.add_paragraph(
        f"Type de monorail : {project.geometry.monorail_type.value}. "
        f"Longueur totale : {project.geometry.total_length_m:.2f} m, "
        f"{len(project.geometry.spans_m)} travée(s), {len(project.geometry.supports)} appui(s), "
        f"{len(project.geometry.brackets)} console(s)."
    )
    document.add_paragraph(
        "Le monorail assure la manutention des pompes, moteurs et pieces de rechange "
        "pour les operations de maintenance du local technique."
    )
    if project.notes:
        document.add_paragraph(project.notes)

    # Chapter 2
    document.add_heading("2. Hypotheses de calcul", level=1)
    _add_table(
        document,
        ["Grandeur", "Valeur", "Unite"],
        [
            ["Profilé", project.section.name, "—"],
            ["Hauteur h", str(project.section.h_mm), "mm"],
            ["Largeur b", str(project.section.b_mm), "mm"],
            ["Aire A", str(project.section.A_mm2), "mm2"],
            ["Inertie Iy", f"{project.section.Iy_mm4:.3e}", "mm4"],
            ["Masse lineique", str(project.section.mass_kg_m), "kg/m"],
            ["Acier", project.steel.name, "—"],
            ["fy", str(project.steel.fy), "MPa"],
            ["Beton", project.concrete.name, "—"],
            ["Norme beton", project.concrete.design_code.value, "—"],
            ["fck", str(project.concrete.fck), "MPa"],
            ["Armatures", project.reinforcement.name, "—"],
            ["Maillage", "8 elements par intervalle (modifiable)", "—"],
        ],
        widths=[6.0, 6.0, 3.0],
    )
    document.add_paragraph(
        "Modelisation : poutre droite 2D à elements finis Euler-Bernoulli avec degres de liberte "
        "u, w, rotation et torsion. N>0 = traction ; M>0 = sagging ; V = -dM/dx."
    )
    document.add_paragraph(f"Proprietes du profile certifiees : {project.section.verified}. Source : {project.section.source}.")

    # Chapter 3
    document.add_heading("3. References reglementaires", level=1)
    _add_table(
        document,
        ["Norme", "Objet", "Domaine / limite"],
        [[ref.code, ref.title, ref.scope + (" ; texte integral non verifie" if not ref.full_text_available else "")] for ref in REFERENCE_REGISTRY.values()],
        widths=[3.5, 6.0, 6.0],
    )
    document.add_paragraph(f"Annexe nationale : {project.regulatory.national_annex}. Edition : {project.regulatory.edition}.")
    document.add_paragraph(
        f"Territoire : {project.regulatory.territory}. Base normative : {project.regulatory.base_annex}. "
        f"Zones territoriales : {project.regulatory.territorial_zones}. "
        f"Confirmees : {project.regulatory.zones_confirmed}."
    )
    document.add_paragraph(
        "Le Maroc suit la normalisation francaise, sous reserve des zones territoriales "
        "(sismicite, vent, neige, temperature et topographie) fournies et confirmees pour le projet."
    )

    # Chapter 4
    document.add_heading("4. Charges et combinaisons", level=1)
    _add_table(
        document,
        ["Combinaison", "gamma_G", "gamma_Q", "psi", "G_Ed [kN]", "Q_Ed [kN]", "Reference", "Statut"],
        [
            [
                str(c["kind"]), f"{c['gamma_g']:.2f}", f"{c['gamma_q']:.2f}",
                "—" if c["psi"] is None else f"{c['psi']:.2f}",
                f"{c['G_Ed_kN']:.2f}", f"{c['Q_Ed_kN']:.2f}", str(c["reference"]), str(c["status"]),
            ]
            for c in report.combination_results
        ],
        widths=[3.6, 1.6, 1.6, 1.2, 2.0, 2.0, 2.8, 2.2],
    )
    document.add_paragraph(
        f"Coefficients dynamiques justifis : {project.dynamic.justifie}. Source : {project.dynamic.source or 'non renseignee'}."
    )
    document.add_paragraph(
        "Les coefficients dynamiques sont saisis sous la responsabilite de l'utilisateur. "
        f"Visa BCT : {project.dynamic.bct_confirmation} ({project.dynamic.bct_reference or 'reference non renseignee'})."
    )
    document.add_paragraph("Les coefficients partiels des actions et les coefficients dynamiques sont appliques separement.")

    # Chapter 5
    document.add_heading("5. Calcul de la poutre metallique", level=1)
    envelope = report.envelope
    _add_table(
        document,
        ["Resultat", "Valeur", "Unite", "Position"],
        [
            ["Moment maximal", f"{envelope.get('critical_M_kNm', 0):.2f}", "kN*m", f"x={envelope.get('critical_position_m', 0):.3f} m"],
            ["Cisaillement maximal", f"{envelope.get('critical_V_kN', 0):.2f}", "kN", "enveloppe"],
            ["Fleche maximale ELS", f"{envelope.get('max_deflection_mm', 0):.2f}", "mm", f"x={envelope.get('max_deflection_position_m', 0):.3f} m"],
        ],
        widths=[6.0, 3.0, 2.5, 5.0],
    )
    document.add_paragraph("Verifications :")
    for verification in report.verifications[:5]:
        document.add_paragraph(
            f"{verification.name} | {verification.reference} | {verification.formula} | "
            f"{verification.substitution} | critere : {verification.criterion} | "
            f"taux : {'—' if verification.utilisation is None else f'{verification.utilisation:.3f}'} | "
            f"{verification.status.value}"
        )

    # Chapter 6
    document.add_heading("6. Calcul des consoles", level=1)
    _add_table(
        document,
        ["Console", "Type", "Saillie [mm]", "V [kN]", "H long. [kN]", "H trans. [kN]", "M [kN*m]", "T [kN*m]"],
        [
            [
                bracket.id,
                bracket.type.value,
                str(bracket.saillie_mm),
                f"{next((f.get('V_kN', 0.0) for f in report.bracket_forces if f['bracket_id'] == bracket.id), 0.0):.2f}",
                f"{next((f.get('H_long_kN', 0.0) for f in report.bracket_forces if f['bracket_id'] == bracket.id), 0.0):.2f}",
                f"{next((f.get('H_trans_kN', 0.0) for f in report.bracket_forces if f['bracket_id'] == bracket.id), 0.0):.2f}",
                f"{next((f.get('M_kNm', 0.0) for f in report.bracket_forces if f['bracket_id'] == bracket.id), 0.0):.2f}",
                f"{next((f.get('T_kNm', 0.0) for f in report.bracket_forces if f['bracket_id'] == bracket.id), 0.0):.2f}",
            ]
            for bracket in project.geometry.brackets
        ],
        widths=[2.4, 3.2, 2.2, 2.0, 2.2, 2.2, 2.2, 2.0],
    )

    # Chapter 7
    document.add_heading("7. Calcul des assemblages", level=1)
    document.add_paragraph(
        "Les assemblages boulonnes et soudures doivent etre verifies selon EN 1993-1-8. "
        "Les verifications non renseignees sont explicitement marquees DONNEES INSUFFISANTES."
    )

    # Chapter 8
    document.add_heading("8. Verification des ancrages", level=1)
    document.add_paragraph(
        f"Type d'ancrage : {project.anchorage.type.value}. Beton fissure : {project.concrete.cracked}. "
        f"Donnees certifiees disponibles : {project.anchorage.certified_data_available}."
    )
    document.add_paragraph(
        "Aucun ancrage chimique n'est assimile a un ancrage mecanique. "
        "Les resistances concrete necessitent les caracteristiques certifiees du systeme retenu."
    )

    # Chapter 9
    document.add_heading("9. Verification des poteaux en beton arme", level=1)
    document.add_paragraph(
        "La resistance globale du poteau ne garantit pas la resistance locale de la zone de fixation. "
        "Cette derniere reste non verifiee tant que les dispositions locales ne sont pas fournies."
    )

    # Chapter 10
    document.add_heading("10. Synthese generale", level=1)
    _add_table(
        document,
        ["Verification", "Taux", "Statut", "Reference"],
        [
            [v.name, "—" if v.utilisation is None else f"{v.utilisation:.3f}", v.status.value, v.reference]
            for v in report.verifications
        ],
        widths=[7.0, 2.0, 3.5, 3.5],
    )
    document.add_paragraph(f"Statut global : {report.overall_status.value}.")
    for warning in report.warnings:
        document.add_paragraph("Avertissement : " + warning)
    document.add_paragraph(DISCLAIMER).italic = True

    # Annexes
    document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    document.add_heading("Annexe A - Tableaux de calcul", level=1)
    _add_table(
        document,
        ["Verification", "Donnees", "Formule", "Substitution", "Resultat", "Critere", "Statut"],
        [
            [
                v.name,
                "; ".join(f"{k}={val}" for k, val in v.inputs.items()),
                v.formula,
                v.substitution,
                "—" if v.result is None else f"{v.result:.3f} {v.result_unit}",
                v.criterion,
                v.status.value,
            ]
            for v in report.verifications
        ],
        widths=[3.2, 3.5, 3.5, 3.5, 2.2, 3.0, 2.1],
    )

    document.add_heading("Annexe B - Diagrammes", level=1)
    for figure in (figures or {}).values():
        _add_figure(document, figure, "Diagramme genere par MED")

    document.add_heading("Annexe C - Tracabilite", level=1)
    _add_table(
        document,
        ["Module", "Horodatage", "Resume", "Empreinte projet"],
        [[t.module, t.timestamp, t.summary, t.project_digest] for t in report.trace],
        widths=[3.5, 4.0, 6.0, 3.0],
    )
    document.save(output)
    return output
