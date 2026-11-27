"""Conversion et affichage des unites (systeme international).

Convention interne MED :
    longueur  -> mm (geometrie), m (poutre)
    force     -> N (interne), kN (affichage)
    moment    -> N*mm (interne), kN*m (affichage)
    contrainte-> MPa (= N/mm2)
    masse     -> kg
"""

from __future__ import annotations

MM_PER_M = 1000.0
N_PER_KN = 1000.0
MPA_PER_GPA = 1000.0


def kn_to_n(value: float) -> float:
    return value * N_PER_KN


def n_to_kn(value: float) -> float:
    return value / N_PER_KN


def m_to_mm(value: float) -> float:
    return value * MM_PER_M


def mm_to_m(value: float) -> float:
    return value / MM_PER_M


def fmt(value: float | None, unit: str = "", digits: int = 2) -> str:
    """Formatage lisible, sans faux chiffrement."""
    if value is None:
        return "—"
    if abs(value) >= 1000:
        return f"{value:,.{digits}f} {unit}".replace(",", " ")
    return f"{value:.{digits}f} {unit}".strip()
