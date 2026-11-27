"""Construction des cas de charge a partir des donnees projet.

Aucun coefficient dynamique n'est cree ici : les facteurs sont those fournis
par l'utilisateur et juges justifie (`DynamicLoadFactors.justifie`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from med.core.models import MonorailProject

GRAVITY_M_S2 = 9.81  # constante physique, non une valeur normative


@dataclass
class PointAction:
    """Action ponctuelle appliquee sur la poutre."""

    x_m: float
    Fy_N: float = 0.0  # vertical, positif vers le haut
    Fx_N: float = 0.0  # axial
    M_Nm: float = 0.0  # moment applique dans le plan
    T_Nm: float = 0.0  # moment de torsion


@dataclass
class LoadCase:
    """Cas de charge complet pour un emplacement donne du palan."""

    name: str
    combination: str
    qy_N_m: float = 0.0  # reparti vertical, positif vers le haut
    qx_N_m: float = 0.0  # reparti axial
    points: list[PointAction] = field(default_factory=list)
    description: str = ""


def beam_self_weight(project: MonorailProject) -> float:
    """Poids propre de la poutre [N/m] (masse lineique x g)."""
    return project.section.mass_kg_m * GRAVITY_M_S2


def permanent_line_load(project: MonorailProject) -> tuple[float, str]:
    """Charge permanente repartie [N/m] et justification de la repartition."""
    length = project.geometry.total_length_m
    if length <= 0:
        return 0.0, "Longueur nulle"
    line = 0.0
    parts: list[str] = []
    if project.permanent.poids_propre_poutre:
        line += beam_self_weight(project)
        parts.append(f"poids propre {beam_self_weight(project):.0f} N/m")
    extra_kN = (
        project.permanent.equipements_fixes_kN
        + project.permanent.accessoires_kN
        + project.permanent.autres_kN
    )
    if extra_kN > 0:
        line += extra_kN * 1000.0 / length
        parts.append(f"{extra_kN:.2f} kN repartis sur {length:.2f} m (hypothese)")
    return line, " + ".join(parts) if parts else "Aucune charge permanente"


def hoist_total_vertical_N(project: MonorailProject, apply_dynamic: bool = True) -> float:
    """Charge verticale totale du palan et de la charge levee [N].

    La charge retenue est le maximum entre charge nominale et charge reelle,
    afin de ne jamais sous-estimer la sollicitation.
    """
    v = project.variable
    static_kN = v.poids_palan_kN + v.poids_chariot_kN + max(v.charge_nominale_kN, v.charge_reelle_kN)
    factor = project.dynamic.vertical if apply_dynamic and project.dynamic.justifie else 1.0
    return static_kN * 1000.0 * factor


def build_load_case(
    project: MonorailProject,
    hoist_position_m: float,
    combination_name: str,
    gamma_g: float = 1.0,
    gamma_q: float = 1.0,
    include_permanent: bool = True,
) -> LoadCase:
    """Construit un cas de charge pour une position du palan.

    `gamma_g` / `gamma_q` sont les coefficients de la combinaison ; les
    coefficients dynamiques sont appliques separement dans `hoist_loads`.
    """
    q_g, q_desc = permanent_line_load(project)
    qy = -gamma_g * q_g if include_permanent else 0.0
    points: list[PointAction] = []
    vertical = hoist_total_vertical_N(project)
    if vertical > 0:
        action = PointAction(x_m=hoist_position_m, Fy_N=-gamma_q * vertical)
        dyn = project.dynamic
        if dyn.justifie and dyn.longitudinal is not None:
            # Effet longitudinal = force axiale selon l'axe de la poutre.
            action.Fx_N = gamma_q * vertical * dyn.longitudinal
        if dyn.justifie and dyn.transversal is not None:
            # Effet transversal = force horizontale perpendiculaire a l'axe.
            # Le modele 2D ne traite pas la flexion laterale : la force est
            # transformee en torsion avec un bras de levier geometrique e=h/2
            # (charge suspendue sous la semelle inferieure) et signalee au
            # module consoles pour verification transversale explicite.
            transverse_N = gamma_q * vertical * dyn.transversal
            lever_arm_m = project.section.h_mm / 2000.0
            action.T_Nm = transverse_N * lever_arm_m
        points.append(action)
    return LoadCase(
        name=f"{combination_name} - palan x={hoist_position_m:.2f} m",
        combination=combination_name,
        qy_N_m=qy,
        qx_N_m=0.0,
        points=points,
        description=f"G : {q_desc} ; Q : {vertical / 1000.0:.2f} kN",
    )
