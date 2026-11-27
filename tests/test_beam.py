"""Comparaison du solveur EF a des cas de reference manuels."""

from __future__ import annotations

import math

import pytest

from med.calculations.beam import BeamSolver
from med.core.enums import SupportKind
from med.core.models import Geometry, Section, SteelMaterial, Support
from med.loads.load_cases import LoadCase, PointAction

SECTION = Section(
    name="Test I", h_mm=300, b_mm=150, tw_mm=7.1, tf_mm=10.7, A_mm2=5380,
    Iy_mm4=83.56e6, Iz_mm4=8.03e6, Wel_y_mm3=557e3, Wel_z_mm3=107e3,
    Wpl_y_mm3=627e3, Wpl_z_mm3=163e3, It_mm4=0.17e6, Iw_mm6=0, mass_kg_m=42.2,
)
STEEL = SteelMaterial(name="S355", fy=355, fu=470)


def solver(spans, supports=None, elements=12):
    geometry = Geometry(spans_m=spans, supports=supports or [])
    return BeamSolver(geometry, SECTION, STEEL, elements_per_interval=elements)


def test_simply_supported_uniform_load():
    s = solver([10.0])
    q = -10_000.0
    solution = s.solve(LoadCase(name="UDL", combination="test", qy_N_m=q))
    reaction = sum(abs(r["Ry_kN"]) for r in solution.reactions) * 1000.0
    assert reaction == pytest.approx(-q * 10.0, rel=1e-6)
    assert solution.M_max == pytest.approx(-q * 10.0**2 / 8.0, rel=2e-3)
    E_I = STEEL.E * 1e6 * SECTION.Iy_mm4 / 1e12
    expected_fleche = 5.0 * abs(q) * 10.0**4 / (384.0 * E_I) * 1000.0
    assert solution.deflection_max_mm == pytest.approx(expected_fleche, rel=2e-3)


def test_simply_supported_mid_point_load():
    s = solver([8.0])
    load = LoadCase(name="P", combination="test", points=[PointAction(x_m=4.0, Fy_N=-100_000.0)])
    solution = s.solve(load)
    assert solution.M_max == pytest.approx(200_000.0, rel=2e-3)
    assert solution.reactions[0]["Ry_kN"] == pytest.approx(50.0, rel=1e-5)
    assert solution.reactions[1]["Ry_kN"] == pytest.approx(50.0, rel=1e-5)


def test_cantilever_tip_load():
    supports = [Support(index=1, x_m=0.0, kind=SupportKind.ENCASTRE)]
    s = solver([5.0], supports)
    load = LoadCase(name="P", combination="test", points=[PointAction(x_m=5.0, Fy_N=-20_000.0)])
    solution = s.solve(load)
    assert solution.reactions[0]["Ry_kN"] == pytest.approx(20.0, rel=1e-5)
    assert solution.M_min == pytest.approx(-100_000.0, rel=2e-3)
    E_I = STEEL.E * 1e6 * SECTION.Iy_mm4 / 1e12
    expected = 20_000.0 * 5.0**3 / (3.0 * E_I) * 1000.0
    assert solution.deflection_max_mm == pytest.approx(expected, rel=2e-3)


def test_continuous_beam_two_spans():
    s = solver([6.0, 6.0])
    q = -12_000.0
    solution = s.solve(LoadCase(name="UDL", combination="test", qy_N_m=q))
    reactions = [r["Ry_kN"] for r in solution.reactions]
    assert len(reactions) == 3
    assert reactions[0] == pytest.approx(0.375 * abs(q) * 6.0 / 1000.0, rel=5e-3)
    assert reactions[1] == pytest.approx(1.25 * abs(q) * 6.0 / 1000.0, rel=5e-3)
    assert solution.M_min < 0  # moment d'appui interne


def test_torsion_equilibrium():
    s = solver([10.0])
    torque = 5_000.0
    solution = s.solve(LoadCase(name="T", combination="test", points=[PointAction(x_m=5.0, T_Nm=torque)]))
    total = sum(r["T_kNm"] for r in solution.reactions) * 1000.0
    assert abs(total) == pytest.approx(torque, rel=1e-4)
    assert math.isfinite(solution.T_Nm.max())


def test_invalid_mesh():
    with pytest.raises(ValueError):
        BeamSolver(Geometry(spans_m=[0.0]), SECTION, STEEL)
