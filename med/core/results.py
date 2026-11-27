"""Objets de resultats et de tracabilite des calculs."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import datetime
from enum import Enum
from typing import Any

from med.core.enums import VerificationStatus


@dataclass
class VerificationResult:
    """Une verification elementaire, totalement tracable."""

    name: str
    reference: str
    inputs: dict[str, Any] = field(default_factory=dict)
    formula: str = ""
    substitution: str = ""
    result: float | None = None
    result_unit: str = ""
    criterion: str = ""
    utilisation: float | None = None
    status: VerificationStatus = VerificationStatus.NON_VERIFIE
    message: str = ""

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass
class CalculationTrace:
    """Trace horodatee d'un calcul (empreinte du projet incluse)."""

    module: str
    project_digest: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    summary: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BeamDiagram:
    """Un diagramme le long de la poutre."""

    name: str
    unit: str
    x: list[float]
    values: list[float]

    @property
    def min(self) -> float:
        return min(self.values) if self.values else 0.0

    @property
    def max(self) -> float:
        return max(self.values) if self.values else 0.0


@dataclass
class CalculationReport:
    """Resultat complet d'un calcul MED."""

    project_name: str = ""
    project_digest: str = ""
    combination_results: list[dict[str, Any]] = field(default_factory=list)
    verifications: list[VerificationResult] = field(default_factory=list)
    diagrams: dict[str, BeamDiagram] = field(default_factory=dict)
    support_reactions: list[dict[str, float]] = field(default_factory=list)
    bracket_forces: list[dict[str, Any]] = field(default_factory=list)
    envelope: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    trace: list[CalculationTrace] = field(default_factory=list)

    @property
    def overall_status(self) -> VerificationStatus:
        if not self.verifications:
            return VerificationStatus.DONNEES_INSUFFISANTES
        statuses = {v.status for v in self.verifications}
        if VerificationStatus.DONNEES_INSUFFISANTES in statuses:
            return VerificationStatus.DONNEES_INSUFFISANTES
        if VerificationStatus.NON_CONFORME in statuses:
            return VerificationStatus.NON_CONFORME
        if VerificationStatus.NON_VERIFIE in statuses:
            return VerificationStatus.NON_VERIFIE
        return VerificationStatus.CONFORME

    def as_dict(self) -> dict[str, Any]:
        """Serialisation complete pour SQLite / Word / Excel."""
        return {
            "project_name": self.project_name,
            "project_digest": self.project_digest,
            "combination_results": self.combination_results,
            "verifications": [v.as_dict() for v in self.verifications],
            "diagrams": {
                key: {
                    "name": d.name,
                    "unit": d.unit,
                    "x": d.x,
                    "values": d.values,
                    "min": d.min,
                    "max": d.max,
                }
                for key, d in self.diagrams.items()
            },
            "support_reactions": self.support_reactions,
            "bracket_forces": self.bracket_forces,
            "envelope": self.envelope,
            "warnings": self.warnings,
            "trace": [t.as_dict() for t in self.trace],
            "overall_status": self.overall_status.value,
        }


def to_jsonable(value: Any) -> Any:
    """Convertit dataclasses / enums / Pydantic en types JSON natifs."""
    if is_dataclass(value) and not isinstance(value, type):
        return {k: to_jsonable(v) for k, v in asdict(value).items()}
    if hasattr(value, "model_dump"):
        return to_jsonable(value.model_dump())
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, Enum):
        return value.value
    return value
