"""Calcul des consoles metalliques et des efforts transmis aux poteaux."""

from __future__ import annotations

import math
from dataclasses import dataclass

from med.core.codes import reference_label
from med.core.enums import VerificationStatus
from med.core.models import Bracket, MonorailProject
from med.core.results import VerificationResult


@dataclass
class BracketForces:
    """Efforts maximaux transmis par une console."""

    bracket_id: str
    V_kN: float
    H_long_kN: float
    H_trans_kN: float
    M_kNm: float
    T_kNm: float


def bracket_forces(project: MonorailProject, reactions: list[dict[str, float]]) -> list[BracketForces]:
    """Deduit les efforts de console des reactions d'appui maximales."""
    from med.loads.load_cases import hoist_total_vertical_N

    vertical = hoist_total_vertical_N(project) / 1000.0
    h_trans = vertical * (project.dynamic.transversal or 0.0) if project.dynamic.justifie else 0.0
    forces: list[BracketForces] = []
    for bracket in project.geometry.brackets:
        reaction = next((r for r in reactions if r["support"] == bracket.support_index), None)
        v_kN = abs(reaction["Ry_kN"]) if reaction else vertical
        h_long_kN = abs(reaction["Rx_kN"]) if reaction else 0.0
        lever_m = bracket.distance_charge_mm / 1000.0
        forces.append(
            BracketForces(
                bracket_id=bracket.id,
                V_kN=v_kN,
                H_long_kN=h_long_kN,
                H_trans_kN=h_trans,
                M_kNm=v_kN * lever_m,
                T_kNm=h_trans * lever_m,
            )
        )
    return forces


def check_bracket(project: MonorailProject, bracket: Bracket, forces: BracketForces) -> list[VerificationResult]:
    """Verifications elementaires d'une console (platine/ame)."""
    steel = project.steel
    Wel = bracket.largeur_mm * bracket.hauteur_mm**2 / 6.0
    M_Rd_Nmm = Wel * steel.fy / steel.gamma_m0
    util_flex = forces.M_kNm * 1.0e6 / M_Rd_Nmm if M_Rd_Nmm > 0 else None
    flex = VerificationResult(
        name=f"Console {bracket.id} - flexion de la section",
        reference=reference_label("EN1993-1-1-6.2.5"),
        inputs={"M_Ed_kNm": forces.M_kNm, "b_mm": bracket.largeur_mm, "h_mm": bracket.hauteur_mm},
        formula="W_el = b*h^2/6 ; M_Rd = W_el*fy/gamma_M0",
        substitution=f"W_el = {Wel:.0f} mm3 ; M_Rd = {M_Rd_Nmm / 1.0e6:.2f} kNm",
        result=M_Rd_Nmm / 1.0e6,
        result_unit="kN*m",
        criterion=f"M_Ed = {forces.M_kNm:.2f} kNm <= {M_Rd_Nmm / 1.0e6:.2f} kNm",
        utilisation=util_flex,
        status=VerificationStatus.CONFORME
        if util_flex is not None and util_flex <= 1.0 and project.section.verified
        else VerificationStatus.NON_VERIFIE,
        message="Section simplifiee : géométrie réelle de la console a confirmer.",
    )

    Av = bracket.largeur_mm * bracket.hauteur_mm
    V_Rd_N = Av * steel.fy / (math.sqrt(3.0) * steel.gamma_m0)
    util_shear = forces.V_kN * 1000.0 / V_Rd_N if V_Rd_N > 0 else None
    shear = VerificationResult(
        name=f"Console {bracket.id} - cisaillement",
        reference=reference_label("EN1993-1-1-6.2.6"),
        inputs={"V_Ed_kN": forces.V_kN, "Av_mm2": Av},
        formula="V_Rd = Av*fy/(sqrt(3)*gamma_M0)",
        substitution=f"V_Rd = {V_Rd_N / 1000.0:.2f} kN",
        result=V_Rd_N / 1000.0,
        result_unit="kN",
        criterion=f"V_Ed = {forces.V_kN:.2f} kN <= {V_Rd_N / 1000.0:.2f} kN",
        utilisation=util_shear,
        status=VerificationStatus.CONFORME
        if util_shear is not None and util_shear <= 1.0 and project.section.verified
        else VerificationStatus.NON_VERIFIE,
        message="Aire de cisaillement simplifiee b*h.",
    )

    local = VerificationResult(
        name=f"Console {bracket.id} - resistance locale des plaques et raidisseurs",
        reference=reference_label("EN1993-1-5"),
        inputs={"epaisseur_ame_mm": bracket.epaisseur_ame_mm, "hauteur_mm": bracket.hauteur_mm},
        formula="Verification des elements de plaque (voilement local)",
        substitution="Elancement et disposition des raidisseurs non verifies",
        result=None,
        result_unit="",
        criterion="Donnees locales insuffisantes",
        utilisation=None,
        status=VerificationStatus.DONNEES_INSUFFISANTES,
        message="Renseigner les raidisseurs/goussets et leur disposition pour lever cette verification.",
    )
    return [flex, shear, local]


def check_bracket_connections(project: MonorailProject, bracket: Bracket, forces: BracketForces) -> list[VerificationResult]:
    """Verifications boulons/soudures : non conforme si donnees manquantes."""
    if bracket.nombre_boulons <= 0 or bracket.diametre_boulon_mm is None:
        return [
            VerificationResult(
                name=f"Console {bracket.id} - assemblage",
                reference=reference_label("EN1993-1-8"),
                inputs={"nombre_boulons": bracket.nombre_boulons},
                formula="Verification boulons/soudures",
                substitution="Nombre de boulons, diametre et classe non renseignes",
                result=None,
                result_unit="",
                criterion="Donnees insuffisantes",
                utilisation=None,
                status=VerificationStatus.DONNEES_INSUFFISANTES,
                message="Definir l'assemblage (boulons ou soudures) avant validation.",
            )
        ]
    return [
        VerificationResult(
            name=f"Console {bracket.id} - assemblage boulonne",
            reference=reference_label("EN1993-1-8"),
            inputs={
                "nombre_boulons": bracket.nombre_boulons,
                "diametre_mm": bracket.diametre_boulon_mm,
                "classe": bracket.classe_boulon,
                "V_kN": forces.V_kN,
            },
            formula="Verification a developper selon le type d'assemblage et la classe de boulons",
            substitution="Caracteristiques de l'assemblage renseignees, calcul detaille non encore implemente",
            result=None,
            result_unit="",
            criterion="Non verifie",
            utilisation=None,
            status=VerificationStatus.NON_VERIFIE,
            message="Module assemblages en cours de developpement (phase 4).",
        )
    ]
