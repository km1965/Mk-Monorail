"""Verifications de la poutre en acier (EN 1993).

Chaque fonction retourne un `VerificationResult` complet : donnees, formule,
substitution, resultat, critere, taux de travail, statut.
"""

from __future__ import annotations

import math

from med.core.codes import reference_label
from med.core.enums import VerificationStatus
from med.core.models import MonorailProject
from med.core.results import VerificationResult


def _status(project: MonorailProject, utilisation: float | None, inputs_confirmed: bool) -> VerificationStatus:
    if utilisation is None:
        return VerificationStatus.DONNEES_INSUFFISANTES
    if utilisation > 1.0:
        return VerificationStatus.NON_CONFORME
    if not project.section.verified or not inputs_confirmed:
        return VerificationStatus.NON_VERIFIE
    return VerificationStatus.CONFORME


def check_bending(project: MonorailProject, M_Ed_Nm: float, inputs_confirmed: bool) -> VerificationResult:
    """M_Rd = W_el,y * fy / gamma_M0 (section de classe 1/2)."""
    section, steel = project.section, project.steel
    M_Rd_Nm = section.Wel_y_mm3 * steel.fy / steel.gamma_m0 / 1000.0
    util = abs(M_Ed_Nm) / M_Rd_Nm if M_Rd_Nm > 0 else None
    return VerificationResult(
        name="Flexion - resistance de la section (M_y,Ed <= M_y,Rd)",
        reference=reference_label("EN1993-1-1-6.2.5"),
        inputs={"M_Ed_kNm": M_Ed_Nm / 1000.0, "Wel_y_mm3": section.Wel_y_mm3, "fy_MPa": steel.fy, "gamma_M0": steel.gamma_m0},
        formula="M_y,Rd = W_el,y * fy / gamma_M0",
        substitution=f"M_y,Rd = {section.Wel_y_mm3:.0f} x {steel.fy:.0f} / {steel.gamma_m0:.2f} = {M_Rd_Nm / 1000.0:.2f} kNm",
        result=M_Rd_Nm / 1000.0,
        result_unit="kN*m",
        criterion=f"M_Ed = {M_Ed_Nm / 1000.0:.2f} kNm <= {M_Rd_Nm / 1000.0:.2f} kNm",
        utilisation=util,
        status=_status(project, util, inputs_confirmed),
        message="Classe de section a confirmer (EN 1993-1-5) avant validation finale.",
    )


def check_shear(project: MonorailProject, V_Ed_N: float, inputs_confirmed: bool) -> VerificationResult:
    """V_Rd = Av * fy / (sqrt(3) * gamma_M0)."""
    section, steel = project.section, project.steel
    V_Rd_N = section.Av_mm2 * steel.fy / (math.sqrt(3.0) * steel.gamma_m0)
    util = abs(V_Ed_N) / V_Rd_N if V_Rd_N > 0 else None
    return VerificationResult(
        name="Cisaillement - resistance de l'ame (V_Ed <= V_Rd)",
        reference=reference_label("EN1993-1-1-6.2.6"),
        inputs={"V_Ed_kN": V_Ed_N / 1000.0, "Av_mm2": section.Av_mm2, "fy_MPa": steel.fy},
        formula="V_Rd = Av * fy / (sqrt(3) * gamma_M0)",
        substitution=f"V_Rd = {section.Av_mm2:.0f} x {steel.fy:.0f} / (sqrt(3) x {steel.gamma_m0:.2f}) = {V_Rd_N / 1000.0:.2f} kN",
        result=V_Rd_N / 1000.0,
        result_unit="kN",
        criterion=f"V_Ed = {V_Ed_N / 1000.0:.2f} kN <= {V_Rd_N / 1000.0:.2f} kN",
        utilisation=util,
        status=_status(project, util, inputs_confirmed),
        message="Av = (h - 2tf) x tw explicite pour les profiles ouverts.",
    )


def check_moment_shear_interaction(
    project: MonorailProject, M_Ed_Nm: float, V_Ed_N: float, inputs_confirmed: bool
) -> VerificationResult:
    """Reduction de M_Rd si V_Ed > 0.5 V_Rd (methode simple)."""
    section, steel = project.section, project.steel
    V_Rd_N = section.Av_mm2 * steel.fy / (math.sqrt(3.0) * steel.gamma_m0)
    if V_Rd_N <= 0:
        util: float | None = None
        M_red_Nm = 0.0
        note = "Resistance au cisaillement nulle"
    else:
        ratio = abs(V_Ed_N) / V_Rd_N
        if ratio <= 0.5:
            rho = 0.0
            note = "V_Ed <= 0.5 V_Rd : aucune reduction (methode simple)"
        else:
            rho = (2.0 * ratio - 1.0) ** 2
            note = "Reduction de la resistance en flexion"
        M_red_Nm = section.Wpl_y_mm3 * (1.0 - rho) * steel.fy / steel.gamma_m0 / 1000.0
        util = abs(M_Ed_Nm) / M_red_Nm if M_red_Nm > 0 else None
    return VerificationResult(
        name="Interaction flexion - cisaillement",
        reference=reference_label("EN1993-1-1-6.2.8"),
        inputs={"V_Ed_kN": V_Ed_N / 1000.0, "V_Rd_kN": V_Rd_N / 1000.0, "rho": rho if V_Rd_N > 0 else None},
        formula="M_y,Rd,red = W_pl,y * (1 - rho) * fy / gamma_M0 ; rho = (2V_Ed/V_Rd - 1)^2 si V_Ed > 0.5 V_Rd",
        substitution=f"V_Ed/V_Rd = {abs(V_Ed_N) / V_Rd_N:.3f} ; M_red = {M_red_Nm / 1000.0:.2f} kNm" if V_Rd_N > 0 else "—",
        result=M_red_Nm / 1000.0,
        result_unit="kN*m",
        criterion=f"M_Ed = {M_Ed_Nm / 1000.0:.2f} kNm <= {M_red_Nm / 1000.0:.2f} kNm",
        utilisation=util,
        status=_status(project, util, inputs_confirmed),
        message=note,
    )


def check_deflection(project: MonorailProject, deflection_max_mm: float, span_max_m: float, inputs_confirmed: bool) -> VerificationResult:
    """Verification ELS des deformations (limite fournie par le projet)."""
    limit = project.limits
    candidates: list[float] = []
    descriptions: list[str] = []
    if limit.deflection_span_ratio is not None and span_max_m > 0:
        candidates.append(span_max_m * 1000.0 / limit.deflection_span_ratio)
        descriptions.append(f"L/{limit.deflection_span_ratio:g} = {candidates[-1]:.2f} mm")
    if limit.deflection_absolute_mm is not None:
        candidates.append(limit.deflection_absolute_mm)
        descriptions.append(f"{limit.deflection_absolute_mm:g} mm")
    if not candidates:
        return VerificationResult(
            name="Deformation - fleche maximale (ELS)",
            reference="A definir contractuellement",
            inputs={"fleche_calcul_ee_mm": deflection_max_mm},
            formula="f_Ed <= f_lim",
            substitution="Aucune limite renseignee",
            result=None,
            result_unit="mm",
            criterion="Limite non renseignee",
            utilisation=None,
            status=VerificationStatus.DONNEES_INSUFFISANTES,
            message="Renseigner L/x ou une fleche absolue dans les parametres.",
        )
    limit_mm = min(candidates)
    util = deflection_max_mm / limit_mm
    return VerificationResult(
        name="Deformation - fleche maximale (ELS)",
        reference=limit.source or "Limite contractuelle a confirmer",
        inputs={"fleche_calculee_mm": deflection_max_mm, "portee_max_m": span_max_m},
        formula="f_Ed <= f_lim",
        substitution=" ; ".join(descriptions),
        result=limit_mm,
        result_unit="mm",
        criterion=f"f_Ed = {deflection_max_mm:.2f} mm <= {limit_mm:.2f} mm",
        utilisation=util,
        status=_status(project, util, inputs_confirmed),
        message="La limite doit etre justifiee par le cahier des charges ou une norme applicable.",
    )


def check_local_bottom_flange(project: MonorailProject, inputs_confirmed: bool) -> VerificationResult:
    """Effet local d'une charge suspendue sous la semelle inferieure.

    La verification exige la longueur de diffusion de la charge et les
    dispositions de raidissage : sans ces donnees, elle reste non verifiee.
    """
    return VerificationResult(
        name="Effets locaux - semelle inferieure (charge suspendue)",
        reference=reference_label("EN1993-1-5"),
        inputs={"h_mm": project.section.h_mm, "b_mm": project.section.b_mm, "tf_mm": project.section.tf_mm},
        formula="M_transverse,Ed <= M_transverse,Rd (plage de semelle en porte-a-faux)",
        substitution="Longueur de diffusion et raidisseurs non renseignes",
        result=None,
        result_unit="kN*m",
        criterion="Donnees locales insuffisantes",
        utilisation=None,
        status=VerificationStatus.DONNEES_INSUFFISANTES,
        message="Renseigner la longueur de diffusion de la charge et les raidisseurs avant verification.",
    )
