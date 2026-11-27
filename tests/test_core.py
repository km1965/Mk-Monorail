"""Tests des modeles, combinaisons et statuts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from med.calculations.combinations import evaluate_combinations
from med.core.demo import demo_project
from med.core.enums import VerificationStatus
from med.core.results import CalculationReport, VerificationResult
from med.core.units import kn_to_n, n_to_kn


def test_default_supports_are_generated():
    project = demo_project()
    assert len(project.geometry.supports) == 3
    assert project.geometry.supports[-1].x_m == pytest.approx(12.0)
    assert project.geometry.total_length_m == pytest.approx(12.0)


def test_digest_is_stable():
    project = demo_project()
    assert project.digest() == project.digest()
    assert len(project.digest()) == 16


def test_section_validation():
    from med.core.models import Section

    data = demo_project().section.model_dump()
    data["A_mm2"] = -1.0
    with pytest.raises(ValidationError):
        Section.model_validate(data)


def test_unit_conversions():
    assert kn_to_n(2.5) == 2500.0
    assert n_to_kn(2500.0) == 2.5


def test_combinations_values():
    project = demo_project()
    results = evaluate_combinations(project)
    uls = next(r for r in results if r.kind.startswith("ELU"))
    assert uls.G_Ed_kN == pytest.approx(1.35 * uls.G_kN)
    assert uls.Q_Ed_kN == pytest.approx(1.5 * uls.Q_kN)
    frequent = next(r for r in results if r.kind.startswith("ELS frequente"))
    assert frequent.status == VerificationStatus.NON_VERIFIE


def test_overall_status_never_ok_when_unverified():
    report = CalculationReport(
        verifications=[
            VerificationResult(name="a", reference="—", status=VerificationStatus.CONFORME),
            VerificationResult(name="b", reference="—", status=VerificationStatus.NON_VERIFIE),
        ]
    )
    assert report.overall_status == VerificationStatus.NON_VERIFIE
    empty = CalculationReport()
    assert empty.overall_status == VerificationStatus.DONNEES_INSUFFISANTES
