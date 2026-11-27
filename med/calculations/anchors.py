"""Verifications des ancrages dans le beton (EN 1992-4).

REGLE IMPERATIVE : un ancrage chimique n'est jamais assimile a un ancrage
mecanique. Sans fiche technique certifiee, aucune resistance concrete n'est
calculee et le statut est DONNEES INSUFFISANTES.
"""

from __future__ import annotations

import math

from med.core.codes import reference_label
from med.core.enums import VerificationStatus
from med.core.models import MonorailProject
from med.core.results import VerificationResult
from med.calculations.brackets import BracketForces


def check_anchors(project: MonorailProject, forces: list[BracketForces]) -> list[VerificationResult]:
    """Verifie les ancrages a partir des efforts de consoles."""
    data = project.anchorage
    reference = reference_label("EN1992-4")
    results: list[VerificationResult] = []
    missing: list[str] = []
    if data.nombre <= 0:
        missing.append("nombre d'ancrages")
    if data.diametre_mm is None:
        missing.append("diametre")
    if data.profondeur_ancrage_mm is None:
        missing.append("profondeur d'ancrage")
    if data.entraxe_horizontal_mm is None or data.entraxe_vertical_mm is None:
        missing.append("entraxes")
    if data.distance_bord_mm is None:
        missing.append("distance aux bords")
    if not data.certified_data_available:
        missing.append("fiche technique certifiee du systeme")

    V_kN = max((f.V_kN for f in forces), default=0.0)
    H_kN = max((math.hypot(f.H_long_kN, f.H_trans_kN) for f in forces), default=0.0)

    if missing:
        results.append(
            VerificationResult(
                name="Ancrages - verification complete (acier + beton + groupes)",
                reference=reference,
                inputs={"type": data.type.value, "effort_traction_kN": V_kN, "effort_cisaillement_kN": H_kN},
                formula="N_Rd, V_Rd, N_k,Rd, V_cp,Rd, interactions et effets de groupe",
                substitution="Donnees manquantes : " + ", ".join(missing),
                result=None,
                result_unit="",
                criterion="Verification impossible : donnees insuffisantes",
                utilisation=None,
                status=VerificationStatus.DONNEES_INSUFFISANTES,
                message="Verification impossible : donnees insuffisantes. Fournir les caracteristiques certifiees du systeme retenu.",
            )
        )
        return results

    # Verification acier simplifiee, explicitement distincte des resistances beton.
    area_mm2 = math.pi * data.diametre_mm**2 / 4.0  # type: ignore[operator]
    N_Rd_kN = data.nombre * area_mm2 * project.reinforcement.fyd / 1000.0
    util = V_kN / N_Rd_kN if N_Rd_kN > 0 else None
    results.append(
        VerificationResult(
            name="Ancrages - rupture de l'acier en traction (approche simplifiee)",
            reference=reference + " [approche simplifiee, non ETA]",
            inputs={
                "nombre": data.nombre,
                "diametre_mm": data.diametre_mm,
                "fyd_MPa": project.reinforcement.fyd,
                "N_Ed_kN": V_kN,
            },
            formula="N_Rd = n * pi*d^2/4 * fyd",
            substitution=f"N_Rd = {data.nombre} x pi x {data.diametre_mm}^2/4 x {project.reinforcement.fyd:.1f} = {N_Rd_kN:.2f} kN",
            result=N_Rd_kN,
            result_unit="kN",
            criterion=f"N_Ed = {V_kN:.2f} kN <= {N_Rd_kN:.2f} kN",
            utilisation=util,
            status=VerificationStatus.NON_VERIFIE,
            message="Resistance acier simplifiee : la resistance certifiee du systeme doit etre utilisee pour la verification finale.",
        )
    )

    for name, message in (
        ("Arrachement / cone de beton en traction", "Resistance characteristic du systeme non fournie (ETA/ATE)"),
        ("Rupture par effet de bord et fendage", "Distances aux bords et caracteristiques certifiees a verifier"),
        ("Cisaillement du beton", "Epaisseur de platine et resistance certifiee requises"),
        ("Interaction traction - cisaillement et effets de groupe", "Courbes d'interaction du systeme non fournies"),
        ("Effet de levier", "Epaisseur de platine et dispositions de serrage non verifiees"),
    ):
        results.append(
            VerificationResult(
                name=f"Ancrages - {name}",
                reference=reference,
                inputs={"type_ancrage": data.type.value, "beton_fissure": project.concrete.cracked},
                formula="Verification according to the certified anchorage system",
                substitution=message,
                result=None,
                result_unit="",
                criterion="Non verifie",
                utilisation=None,
                status=VerificationStatus.DONNEES_INSUFFISANTES,
                message="Verification impossible : donnees insuffisantes.",
            )
        )
    return results
