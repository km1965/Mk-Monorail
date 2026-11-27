"""Verifications simplifiees du poteau en beton arme (EN 1992-1-1).

Ces calculs sont explicitement presentes comme simplifes : ils ne remplacent
pas une verification complete (second ordre, torsion, zone d'ancrage locale).
"""

from __future__ import annotations

from dataclasses import dataclass

from med.core.codes import reference_label
from med.core.enums import ConcreteStandard, VerificationStatus
from med.core.models import MonorailProject
from med.core.results import VerificationResult
from med.calculations.brackets import BracketForces


@dataclass
class ColumnActions:
    N_kN: float
    M_kNm: float
    V_kN: float


def column_actions(project: MonorailProject, forces: list[BracketForces]) -> ColumnActions:
    """Sollicitations du poteau = preexistant + efforts de consoles."""
    col = project.column
    V = sum(f.V_kN for f in forces)
    H = sum(abs(f.H_long_kN) for f in forces)
    # Moment transmis au poteau : moment de console + effet de l'excentricite
    e_m = project.geometry.poteau_largeur_mm / 2000.0
    M = sum(f.M_kNm + f.V_kN * e_m for f in forces)
    return ColumnActions(
        N_kN=col.N_existant_kN + V,
        M_kNm=col.M_existant_kNm + M + H * project.geometry.hauteur_installation_m,
        V_kN=col.V_existant_kN + H,
    )


def check_column(project: MonorailProject, actions: ColumnActions) -> list[VerificationResult]:
    """Flexion composee, cisaillement et verification locale."""
    col, concrete, steel = project.column, project.concrete, project.reinforcement
    use_bael = concrete.design_code is ConcreteStandard.BAEL91_MOD99
    beton_ref = "BAEL91" if use_bael else "EN1992-1-1"
    beton_note = (
        " Regles BAEL 91 modifie 99 non implementees dans MED : verification declarative, NON VERIFIE."
        if use_bael
        else ""
    )
    nm_clause = "" if use_bael else " §3.1.7/6.1 [texte integral non verifie]"
    shear_clause = "" if use_bael else " §6.2.2 eq. (6.2.a) [texte integral non verifie]"
    b = col.largeur_mm
    h = col.profondeur_mm
    d = h - concrete.cover_mm - col.diametre_cadre_mm - col.diametre_barre_mm / 2.0
    As = col.As_mm2
    fcd, fyd = concrete.fcd, steel.fyd
    lambda_x = 0.8  # bloc rectangulaire simplifie (eta=1, lambda=0.8)
    x = As * fyd / (0.8 * fcd * b) if fcd > 0 and b > 0 else 0.0
    if x <= 0 or d <= lambda_x * x / 2.0:
        M_Rd_kNm = 0.0
    else:
        M_Rd_kNm = (As * fyd * (d - lambda_x * x / 2.0)) / 1.0e6
    N_Rd_kN = (0.8 * fcd * b * lambda_x * x + As * fyd) / 1000.0
    util_nm = actions.N_kN / N_Rd_kN + abs(actions.M_kNm) / M_Rd_kNm if N_Rd_kN > 0 and M_Rd_kNm > 0 else None
    nm = VerificationResult(
        name="Poteau BA - flexion composee (interaction N-M simplifiee)",
        reference=reference_label(beton_ref) + nm_clause,
        inputs={
            "b_mm": b,
            "h_mm": h,
            "d_mm": d,
            "As_mm2": As,
            "fcd_MPa": fcd,
            "fyd_MPa": fyd,
            "N_Ed_kN": actions.N_kN,
            "M_Ed_kNm": actions.M_kNm,
        },
        formula="x = As*fyd/(0.8*fcd*b) ; M_Rd = As*fyd*(d - lambda*x/2) ; N_Rd = 0.8*fcd*b*lambda*x + As*fyd",
        substitution=f"x = {x:.1f} mm, M_Rd = {M_Rd_kNm:.2f} kNm, N_Rd = {N_Rd_kN:.2f} kN",
        result=M_Rd_kNm,
        result_unit="kN*m",
        criterion=f"N/N_Rd + M/M_Rd = {util_nm:.3f} <= 1" if util_nm is not None else "Section non calculable",
        utilisation=util_nm,
        status=VerificationStatus.NON_VERIFIE,
        message="Interaction lineaire simplifiee : remplacer par le diagramme d'interaction complet et controler le second ordre." + beton_note,
    )

    rho = min(As / (b * d), 0.02) if b * d > 0 else 0.0
    k = min(1.0 + (200.0 / d) ** 0.5, 2.0) if d > 0 else 1.0
    v_rdc = 0.18 / concrete.gamma_c * k * (100.0 * rho * concrete.fck) ** (1.0 / 3.0) * b * d / 1000.0
    util_v = actions.V_kN / v_rdc if v_rdc > 0 else None
    shear = VerificationResult(
        name="Poteau BA - cisaillement (formule simplifiee sans armature de cisaillement)",
        reference=reference_label(beton_ref) + shear_clause,
        inputs={"V_Ed_kN": actions.V_kN, "rho": rho, "k": k, "d_mm": d, "fck_MPa": concrete.fck},
        formula="V_Rd,c = CRd,c*k*(100*rho*fck)^(1/3)*b*d ; CRd,c = 0.18/gamma_C",
        substitution=f"V_Rd,c = {v_rdc:.2f} kN",
        result=v_rdc,
        result_unit="kN",
        criterion=f"V_Ed = {actions.V_kN:.2f} kN <= {v_rdc:.2f} kN",
        utilisation=util_v,
        status=VerificationStatus.NON_VERIFIE,
        message="Ne prend pas en compte les cadres ni l'influence de l'effort normal : a completer." + beton_note,
    )
    local = VerificationResult(
        name="Poteau BA - zone locale au droit de la fixation",
        reference=reference_label(beton_ref),
        inputs={"epaisseur_poteau_mm": project.geometry.poteau_largeur_mm},
        formula="Verification locale (eclatement, fendage, transfert d'effort)",
        substitution="Non traitee par le calcul global du poteau",
        result=None,
        result_unit="",
        criterion="Non verifie",
        utilisation=None,
        status=VerificationStatus.DONNEES_INSUFFISANTES,
        message="La capacite globale du poteau ne garantit pas la resistance locale de la zone d'ancrage." + beton_note,
    )
    return [nm, shear, local]
