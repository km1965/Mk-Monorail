"""Combinaisons d'actions selon EN 1990 (coefficients configurables).

Les coefficients partiels des actions et les coefficients dynamiques sont
appliques en deux etapes distinctes et jamais melanges :
    G_Ed = gamma_G * G_k
    Q_Ed = gamma_Q * psi * Q_k     (psi = 1 hors ELS frequente/quasi)
    Q_k inclut deja les facteurs dynamiques justifies de l'appareil.
"""

from __future__ import annotations

from dataclasses import dataclass

from med.core.codes import reference_label
from med.core.enums import VerificationStatus
from med.core.models import CombinationRule, MonorailProject
from med.loads.load_cases import permanent_line_load


@dataclass
class CombinationResult:
    name: str
    kind: str
    gamma_g: float
    gamma_q: float
    psi: float | None
    G_kN: float
    Q_kN: float
    G_Ed_kN: float
    Q_Ed_kN: float
    reference: str
    justification: str
    status: VerificationStatus
    confirmed: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "kind": self.kind,
            "gamma_g": self.gamma_g,
            "gamma_q": self.gamma_q,
            "psi": self.psi,
            "G_kN": self.G_kN,
            "Q_kN": self.Q_kN,
            "G_Ed_kN": self.G_Ed_kN,
            "Q_Ed_kN": self.Q_Ed_kN,
            "reference": self.reference,
            "justification": self.justification,
            "status": self.status.value,
            "confirmed": self.confirmed,
        }


def _psi_for(rule: CombinationRule) -> float | None:
    if rule.kind.value.startswith("ELS frequente"):
        return rule.psi1
    if rule.kind.value.startswith("ELS quasi"):
        return rule.psi2
    return 1.0


def evaluate_combinations(project: MonorailProject) -> list[CombinationResult]:
    """Evalue toutes les combinaisons declarees dans les parametres."""
    length = project.geometry.total_length_m
    G_line_N_m, G_description = permanent_line_load(project)
    G_kN = G_line_N_m * length / 1000.0
    Q_kN = (
        project.variable.poids_palan_kN
        + project.variable.poids_chariot_kN
        + max(project.variable.charge_nominale_kN, project.variable.charge_reelle_kN)
    ) * (project.dynamic.vertical if project.dynamic.justifie and project.dynamic.vertical else 1.0)
    results: list[CombinationResult] = []
    for rule in project.regulatory.rules:
        psi = _psi_for(rule)
        reference = reference_label(rule.reference_key)
        justification = f"G = {G_description} ; Q = palan + charge levee ; psi = {psi if psi is not None else 'non renseigne'}"
        if psi is None:
            results.append(
                CombinationResult(
                    name=rule.kind.value,
                    kind=rule.kind.value,
                    gamma_g=rule.gamma_g,
                    gamma_q=rule.gamma_q,
                    psi=None,
                    G_kN=G_kN,
                    Q_kN=Q_kN,
                    G_Ed_kN=0.0,
                    Q_Ed_kN=0.0,
                    reference=reference,
                    justification=justification,
                    status=VerificationStatus.DONNEES_INSUFFISANTES,
                    confirmed=rule.confirmed,
                )
            )
            continue
        results.append(
            CombinationResult(
                name=rule.kind.value,
                kind=rule.kind.value,
                gamma_g=rule.gamma_g,
                gamma_q=rule.gamma_q,
                psi=psi,
                G_kN=G_kN,
                Q_kN=Q_kN,
                G_Ed_kN=rule.gamma_g * G_kN,
                Q_Ed_kN=rule.gamma_q * psi * Q_kN,
                reference=reference,
                justification=justification + ("" if rule.confirmed else " ; coefficients non confirmes pour le projet"),
                status=VerificationStatus.CONFORME
                if rule.confirmed
                else VerificationStatus.NON_VERIFIE,
                confirmed=rule.confirmed,
            )
        )
    return results
