"""Bibliotheque de materiaux (acier, beton, armatures).

Les valeurs ci-dessous sont des valeurs usuelles de nuance, fournies a titre
de point de depart. Elles sont explicitement marquees comme a confirmer.
"""

from __future__ import annotations

from med.core.models import ConcreteMaterial, ReinforcementMaterial, SteelMaterial

STEELS: dict[str, SteelMaterial] = {
    "S235": SteelMaterial(name="S235", fy=235.0, fu=360.0, source="Nuance usuelle - a confirmer"),
    "S275": SteelMaterial(name="S275", fy=275.0, fu=430.0, source="Nuance usuelle - a confirmer"),
    "S355": SteelMaterial(name="S355", fy=355.0, fu=470.0, source="Nuance usuelle - a confirmer"),
}

CONCRETES: dict[str, ConcreteMaterial] = {
    "C20/25": ConcreteMaterial(name="C20/25", fck=20.0, source="Classe usuelle - a confirmer"),
    "C25/30": ConcreteMaterial(name="C25/30", fck=25.0, source="Classe usuelle - a confirmer"),
    "C30/37": ConcreteMaterial(name="C30/37", fck=30.0, source="Classe usuelle - a confirmer"),
    "C35/45": ConcreteMaterial(name="C35/45", fck=35.0, source="Classe usuelle - a confirmer"),
}

REINFORCEMENTS: dict[str, ReinforcementMaterial] = {
    "B500B": ReinforcementMaterial(name="B500B", fyk=500.0, source="Nuance usuelle - a confirmer"),
    "B500C": ReinforcementMaterial(name="B500C", fyk=500.0, source="Nuance usuelle - a confirmer"),
}


def list_steels() -> list[str]:
    return sorted(STEELS)


def list_concretes() -> list[str]:
    return sorted(CONCRETES)


def list_reinforcements() -> list[str]:
    return sorted(REINFORCEMENTS)
