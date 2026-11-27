"""Orchestrateur de calcul MED.

Enchaine : combinaisons -> deplacement du palan -> enveloppe -> verifications
-> diagrammes -> tracabilite. Aucune I/O graphique ici.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar

from med.calculations.anchors import check_anchors
from med.calculations.beam import BeamSolver
from med.calculations.brackets import bracket_forces, check_bracket, check_bracket_connections
from med.calculations.combinations import evaluate_combinations
from med.calculations.concrete import check_column, column_actions
from med.calculations.steel_checks import (
    check_bending,
    check_deflection,
    check_local_bottom_flange,
    check_moment_shear_interaction,
    check_shear,
)
from med.core.enums import CombinationKind, ConcreteStandard, VerificationStatus
from med.core.models import MonorailProject
from med.core.results import BeamDiagram, CalculationReport, CalculationTrace, VerificationResult
from med.loads.load_cases import build_load_case


def _positions(project: MonorailProject, step_m: float) -> list[float]:
    """Positions du palan : explicites ou balayage regulier avec extremites."""
    explicit = [p for p in project.variable.positions_m if 0.0 <= p <= project.geometry.total_length_m]
    if explicit:
        return sorted(set(explicit + [0.0, project.geometry.total_length_m]))
    if step_m <= 0:
        raise ValueError("Le pas de deplacement doit etre positif")
    length = project.geometry.total_length_m
    count = max(2, int(np.ceil(length / step_m)))
    return [length * i / count for i in range(count + 1)]


def _rule_for(project: MonorailProject, kind: CombinationKind):
    return next((r for r in project.regulatory.rules if r.kind == kind), None)


def analyse_project(
    project: MonorailProject,
    step_m: float = 0.5,
    refine: bool = True,
    elements_per_interval: int = 8,
) -> CalculationReport:
    """Analyse complete du projet et retourne un rapport de calcul."""
    report = CalculationReport(project_name=project.metadata.name, project_digest=project.digest())
    combinations = evaluate_combinations(project)
    report.combination_results = [c.as_dict() for c in combinations]

    uls_rule = _rule_for(project, CombinationKind.ELU_FONDAMENTALE)
    els_rule = _rule_for(project, CombinationKind.ELS_CARACTERISTIQUE)
    if uls_rule is None or els_rule is None:
        uls_rule = uls_rule or project.regulatory.rules[0]
        els_rule = els_rule or uls_rule
    bct_ok = project.dynamic.bct_confirmation is True
    inputs_confirmed = bool(
        uls_rule.confirmed and project.dynamic.justifie and bct_ok and project.section.verified
    )

    if not project.dynamic.justifie:
        report.warnings.append("Coefficients dynamiques non justifies par l'utilisateur : verifications acier NON VERIFIE.")
    elif project.dynamic.bct_confirmation is None:
        report.warnings.append(
            "Coefficients dynamiques saisis sous la responsabilite de l'utilisateur : visa BCT en attente."
        )
    elif project.dynamic.bct_confirmation is False:
        report.warnings.append("Coefficients dynamiques rejetes par le BCT : verifications acier NON CONFORME.")
    if not project.section.verified:
        report.warnings.append("Proprietes du profile non certifiees : importer une fiche catalogue.")
    if not uls_rule.confirmed:
        report.warnings.append("Coefficients de combinaison non confirmes pour le projet.")
    if project.regulatory.territory.casefold() == "maroc" and not project.regulatory.zones_confirmed:
        report.warnings.append(
            "Maroc : annexe francaise retenue comme base ; zones sismique, vent, neige, temperature et "
            "topographie a fournir et a confirmer."
        )
    if project.concrete.design_code is ConcreteStandard.BAEL91_MOD99:
        report.warnings.append(
            "Regles BAEL 91 modifie 99 selectionnees : non implementees dans MED, verifications beton NON VERIFIE."
        )
    if project.limits.deflection_span_ratio is None and project.limits.deflection_absolute_mm is None:
        report.warnings.append("Limite de fleche non renseignee.")
    if project.variable.poids_palan_kN <= 0 or project.variable.charge_nominale_kN <= 0:
        report.warnings.append("Caracteristiques du palan ou charge nominale incomplete(s).")
    if not project.geometry.brackets:
        report.warnings.append("Aucune console definie : verifications de consoles impossible.")
    if not project.anchorage.certified_data_available:
        report.warnings.append("Verification impossible : donnees insuffisantes pour les ancrages.")

    solver = BeamSolver(project.geometry, project.section, project.steel, elements_per_interval)

    def evaluate(position: float, rule, use_uls: bool = True):
        case = build_load_case(
            project,
            position,
            rule.kind.value,
            gamma_g=rule.gamma_g,
            gamma_q=rule.gamma_q,
        )
        return solver.solve(case)

    positions = _positions(project, step_m)
    best_position = positions[0]
    best_solution = None
    worst_deflection_position = positions[0]
    worst_deflection = 0.0
    envelope_rows: list[dict[str, float]] = []

    for position in positions:
        solution = evaluate(position, uls_rule)
        m_abs = max(abs(solution.M_max), abs(solution.M_min))
        if best_solution is None or m_abs > max(abs(best_solution.M_max), abs(best_solution.M_min)):
            best_solution, best_position = solution, position
        if solution.deflection_max_mm > worst_deflection:
            worst_deflection = solution.deflection_max_mm
            worst_deflection_position = position
        envelope_rows.append(
            {
                "x_m": position,
                "M_max_kNm": solution.M_max / 1000.0,
                "M_min_kNm": solution.M_min / 1000.0,
                "V_max_kN": solution.V_max_abs / 1000.0,
                "fleche_mm": solution.deflection_max_mm,
                "Ry_max_kN": max((abs(r["Ry_kN"]) for r in solution.reactions), default=0.0),
            }
        )

    # Recherche raffinee du moment critique entre les deux positions voisines.
    if refine and len(positions) > 2:
        idx = positions.index(best_position)
        lower = positions[max(0, idx - 1)]
        upper = positions[min(len(positions) - 1, idx + 1)]
        if upper > lower:
            def objective(x: float) -> float:
                sol = evaluate(float(x), uls_rule)
                return -max(abs(sol.M_max), abs(sol.M_min))

            try:
                result = minimize_scalar(objective, bounds=(lower, upper), method="bounded", options={"xatol": 1e-3})
                if result.success:
                    candidate = float(result.x)
                    candidate_solution = evaluate(candidate, uls_rule)
                    best_solution = candidate_solution
                    best_position = candidate
            except Exception as exc:  # pragma: no cover - robustesse
                report.warnings.append(f"Recherche raffinee impossible : {exc}")

    if best_solution is None:
        raise RuntimeError("Aucune position de palan n'a pu etre calculee")
    governing = best_solution
    reaction_envelope = governing.reactions
    service_solution = evaluate(worst_deflection_position, els_rule)
    service_deflection_mm = service_solution.deflection_max_mm

    # Diagrammes de la combination governing (ELU) et de la fleche ELS.
    for key, array, name, unit in (
        ("N", governing.N_N, "Effort normal N(x)", "kN"),
        ("V", governing.V_N, "Effort tranchant V(x)", "kN"),
        ("M", governing.M_Nm, "Moment fléchissant M(x)", "kN*m"),
        ("T", governing.T_Nm, "Moment de torsion T(x)", "kN*m"),
        ("W", governing.w_m, "Déformée w(x)", "mm"),
    ):
        values = array / 1000.0 if key != "W" else array * 1000.0
        report.diagrams[key] = BeamDiagram(name=name, unit=unit, x=governing.x_m.tolist(), values=values.tolist())

    report.diagrams["W_ELS"] = BeamDiagram(
        name="Déformée ELS",
        unit="mm",
        x=service_solution.x_m.tolist(),
        values=(service_solution.w_m * 1000.0).tolist(),
    )
    report.support_reactions = reaction_envelope
    report.envelope = {
        "positions": positions,
        "rows": envelope_rows,
        "critical_position_m": best_position,
        "critical_M_kNm": governing.M_max / 1000.0,
        "critical_V_kN": governing.V_max_abs / 1000.0,
        "max_deflection_mm": service_deflection_mm,
        "max_deflection_position_m": worst_deflection_position,
        "refined": refine,
    }

    # Verifications
    v_ed = governing.M_Nm[np.argmax(np.abs(governing.M_Nm))]
    v_shear = governing.V_N[np.argmax(np.abs(governing.V_N))]
    span_max = max(project.geometry.spans_m, default=0.0)
    checks: list[VerificationResult] = [
        check_bending(project, float(v_ed), inputs_confirmed),
        check_shear(project, float(v_shear), inputs_confirmed),
        check_moment_shear_interaction(project, float(v_ed), float(v_shear), inputs_confirmed),
        check_deflection(project, service_deflection_mm, span_max, inputs_confirmed),
        check_local_bottom_flange(project, inputs_confirmed),
    ]
    forces = bracket_forces(project, reaction_envelope)
    report.bracket_forces = [
        {
            "bracket_id": f.bracket_id,
            "V_kN": f.V_kN,
            "H_long_kN": f.H_long_kN,
            "H_trans_kN": f.H_trans_kN,
            "M_kNm": f.M_kNm,
            "T_kNm": f.T_kNm,
        }
        for f in forces
    ]
    for bracket in project.geometry.brackets:
        force = next(f for f in forces if f.bracket_id == bracket.id)
        checks.extend(check_bracket(project, bracket, force))
        checks.extend(check_bracket_connections(project, bracket, force))
    checks.extend(check_column(project, column_actions(project, forces)))
    checks.extend(check_anchors(project, forces))
    report.verifications = checks

    report.trace.append(
        CalculationTrace(
            module="calculations.engine",
            project_digest=report.project_digest,
            summary=f"{len(positions)} positions analysees, critique x={best_position:.3f} m",
        )
    )
    report.trace.append(
        CalculationTrace(
            module="calculations.beam",
            project_digest=report.project_digest,
            summary=f"{len(solver.elements)} elements, statut global {report.overall_status.value}",
        )
    )
    return report
