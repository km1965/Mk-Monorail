"""Tests du moteur d'orchestration et de l'enveloppe mobile."""

from __future__ import annotations

import pytest

from med.calculations.engine import analyse_project
from med.core.demo import demo_project
from med.core.enums import CombinationKind, VerificationStatus
from med.core.models import Bracket


def test_demo_analysis_runs():
    project = demo_project()
    report = analyse_project(project, step_m=1.0)
    assert set(report.diagrams) >= {"N", "V", "M", "T", "W", "W_ELS"}
    assert len(report.verifications) > 10
    assert report.envelope["critical_position_m"] >= 0.0
    assert report.envelope["critical_position_m"] <= project.geometry.total_length_m
    assert report.envelope["rows"]
    assert report.trace
    assert report.overall_status in set(VerificationStatus)


def test_missing_anchor_data_is_not_conforme():
    project = demo_project()
    report = analyse_project(project, step_m=2.0)
    anchors = [v for v in report.verifications if v.name.startswith("Ancrages")]
    assert anchors
    assert any(v.status == VerificationStatus.DONNEES_INSUFFISANTES for v in anchors)
    assert any("donnees insuffisantes" in w.lower() for w in report.warnings)


def test_no_bracket_warning():
    project = demo_project()
    project.geometry.brackets = []
    report = analyse_project(project, step_m=3.0)
    assert any("console" in w.lower() for w in report.warnings)


def test_explicit_positions_are_used():
    project = demo_project()
    project.variable.positions_m = [0.0, 6.0, 12.0]
    report = analyse_project(project, step_m=0.5, refine=False)
    assert len(report.envelope["rows"]) == 3


def test_uls_rule_is_used():
    project = demo_project()
    uls = next(r for r in project.regulatory.rules if r.kind == CombinationKind.ELU_FONDAMENTALE)
    uls.gamma_q = 1.7
    report = analyse_project(project, step_m=2.0, refine=False)
    assert report.combination_results[0]["gamma_q"] == pytest.approx(1.7)


def test_invalid_step():
    with pytest.raises(ValueError):
        analyse_project(demo_project(), step_m=0.0)
