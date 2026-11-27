"""Poutre 2D par la methode des elements finis (Euler-Bernoulli).

Degres de liberte par noeud : u (axial), w (vertical), theta (rotation),
phi (torsion). Les elements sont collineaires selon l'axe X global.

Conventions signes explicites :
    N > 0 : traction
    M > 0 : flexion sagging (moment positif dans la semelle inferieure)
    V = -dM/dx
    w > 0 : deplacement vers le haut (donc w < 0 = fleche descendante)
    qy > 0 : charge repartie vers le haut
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from scipy.linalg import solve as dense_solve

from med.core.models import Geometry, Section, SteelMaterial, Support
from med.loads.load_cases import LoadCase

DOF_PER_NODE = 4  # u, w, theta, phi


@dataclass
class BeamSolution:
    """Resultats d'un cas de charge sur la poutre."""

    x_m: np.ndarray
    N_N: np.ndarray
    V_N: np.ndarray
    M_Nm: np.ndarray
    T_Nm: np.ndarray
    w_m: np.ndarray
    theta_rad: np.ndarray
    reactions: list[dict[str, float]] = field(default_factory=list)

    @property
    def M_max(self) -> float:
        return float(np.max(self.M_Nm)) if self.M_Nm.size else 0.0

    @property
    def M_min(self) -> float:
        return float(np.min(self.M_Nm)) if self.M_Nm.size else 0.0

    @property
    def V_max_abs(self) -> float:
        return float(np.max(np.abs(self.V_N))) if self.V_N.size else 0.0

    @property
    def deflection_max_mm(self) -> float:
        return float(np.max(np.abs(self.w_m)) * 1000.0) if self.w_m.size else 0.0

    def as_dict(self) -> dict[str, object]:
        return {
            "x_m": self.x_m.tolist(),
            "N_N": self.N_N.tolist(),
            "V_N": self.V_N.tolist(),
            "M_Nm": self.M_Nm.tolist(),
            "T_Nm": self.T_Nm.tolist(),
            "w_m": self.w_m.tolist(),
            "theta_rad": self.theta_rad.tolist(),
            "reactions": self.reactions,
            "M_max_kNm": self.M_max / 1000.0,
            "M_min_kNm": self.M_min / 1000.0,
            "V_max_abs_kN": self.V_max_abs / 1000.0,
            "deflection_max_mm": self.deflection_max_mm,
        }


class BeamSolver:
    """Solveur de poutre continue avec appuis simples, encastres ou elastiques.

    Le mailillage est construit a partir des travées et des appuis ; chaque
    intervalle est decoupe en `elements_per_interval` elements.
    """

    def __init__(
        self,
        geometry: Geometry,
        section: Section,
        steel: SteelMaterial,
        elements_per_interval: int = 8,
    ) -> None:
        if elements_per_interval < 2:
            raise ValueError("Au moins 2 elements par intervalle sont necessaires")
        self.geometry = geometry
        self.section = section
        self.steel = steel
        self.elements_per_interval = elements_per_interval
        self.nodes, self.elements = self._build_mesh()
        self.E = steel.E * 1.0e6  # N/m2 (MPa = N/mm2 -> x1e6)
        self.G = steel.E / (2.0 * (1.0 + steel.nu))  # N/m2
        self.A = section.A_mm2 / 1.0e6  # m2
        self.Iy = section.Iy_mm4 / 1.0e12  # m4
        self.It = section.It_mm4 / 1.0e12  # m4

    def _build_mesh(self) -> tuple[np.ndarray, np.ndarray]:
        """Retourne (noeuds [m], elements [i, j])."""
        length = self.geometry.total_length_m
        if length <= 0:
            raise ValueError("La longueur totale doit etre positive")
        breaks = {0.0, length}
        x = 0.0
        for span in self.geometry.spans_m:
            x += span
            breaks.add(round(x, 9))
        for support in self.geometry.supports:
            breaks.add(round(support.x_m, 9))
        ordered = sorted(v for v in breaks if 0.0 <= v <= length)
        nodes: list[float] = [ordered[0]]
        for start, end in zip(ordered[:-1], ordered[1:]):
            if end - start <= 1e-9:
                continue
            for k in range(1, self.elements_per_interval + 1):
                nodes.append(start + (end - start) * k / self.elements_per_interval)
        node_array = np.array(nodes, dtype=float)
        elements = np.array([[i, i + 1] for i in range(len(nodes) - 1)], dtype=int)
        return node_array, elements

    @staticmethod
    def _hermite(xi: float, length: float) -> tuple[float, float, float, float]:
        """Fonctions de forme de flexion N1,N2,N3,N4."""
        return (
            1.0 - 3.0 * xi**2 + 2.0 * xi**3,
            length * (xi - 2.0 * xi**2 + xi**3),
            3.0 * xi**2 - 2.0 * xi**3,
            length * (-xi**2 + xi**3),
        )

    def _element_stiffness(self, length: float) -> np.ndarray:
        """Matrice de rigidite locale 8x8 (u,w,theta,phi par noeud)."""
        k = np.zeros((8, 8), dtype=float)
        ea_l = self.E * self.A / length
        k[0, 0] = k[4, 4] = ea_l
        k[0, 4] = k[4, 0] = -ea_l

        ei = self.E * self.Iy
        c = 12.0 * ei / length**3
        b = 6.0 * ei / length**2
        d = 4.0 * ei / length
        e = 2.0 * ei / length
        idx = [1, 2, 5, 6]
        block = np.array(
            [[c, b, -c, b], [b, d, -b, e], [-c, -b, c, -b], [b, e, -b, d]],
            dtype=float,
        )
        for i, gi in enumerate(idx):
            for j, gj in enumerate(idx):
                k[gi, gj] = block[i, j]

        gj = self.G * self.It / length
        k[3, 3] = k[7, 7] = gj
        k[3, 7] = k[7, 3] = -gj
        return k

    def _equivalent_load(self, load: LoadCase, i: int, j: int) -> np.ndarray:
        """Vecteur de charges equivalentes aux noeuds pour un element."""
        f = np.zeros(8, dtype=float)
        length = self.nodes[j] - self.nodes[i]
        qy = load.qy_N_m
        qx = load.qx_N_m
        f[1] += qy * length / 2.0
        f[2] += qy * length**2 / 12.0
        f[5] += qy * length / 2.0
        f[6] -= qy * length**2 / 12.0
        f[0] += qx * length / 2.0
        f[4] += qx * length / 2.0

        for action in load.points:
            # Une charge ponctuelle sur un noeud partage est rattachee a
            # l'element de gauche : l'element de droite doit rester sans
            # charge nodale pour que la recuperations des efforts soit correcte.
            eps = 1e-9
            at_left_node = abs(action.x_m - self.nodes[i]) <= eps and i != 0
            belongs = (
                self.nodes[i] - eps < action.x_m <= self.nodes[j] + eps
                and not at_left_node
            )
            if belongs:
                xi = (action.x_m - self.nodes[i]) / length
                n1, n2, n3, n4 = self._hermite(xi, length)
                f[1] += action.Fy_N * n1
                f[2] += action.Fy_N * n2
                f[5] += action.Fy_N * n3
                f[6] += action.Fy_N * n4
                f[0] += action.Fx_N * (1.0 - xi)
                f[4] += action.Fx_N * xi
                # Moment concentre : travail virtuel M * dtheta
                f[2] += action.M_Nm * (1.0 - 4.0 * xi + 3.0 * xi**2)
                f[6] += action.M_Nm * (-2.0 * xi + 3.0 * xi**2)
                f[3] += action.T_Nm * (1.0 - xi)
                f[7] += action.T_Nm * xi
        return f

    def _constraints(self) -> tuple[list[int], dict[int, float]]:
        """DOF fixes et raideurs de ressort pour appuis elastiques."""
        fixed: set[int] = set()
        springs: dict[int, float] = {}
        node_of_support: dict[int, int] = {}
        for support in self.geometry.supports:
            node = int(np.argmin(np.abs(self.nodes - support.x_m)))
            if abs(self.nodes[node] - support.x_m) > 1e-6:
                raise ValueError(f"Appui {support.index} hors du maillage")
            node_of_support[support.index] = node
        if not node_of_support:
            return [], springs

        first_node = node_of_support[min(node_of_support)]
        fixed.add(first_node * DOF_PER_NODE)  # ancrage axial global
        fixed.add(first_node * DOF_PER_NODE + 3)  # torsion : reference minimum

        for support in self.geometry.supports:
            node = node_of_support[support.index]
            base = node * DOF_PER_NODE
            if support.kind.value.startswith("Encastre"):
                fixed.update({base, base + 1, base + 2, base + 3})
            elif support.stiffness_kN_m is not None:
                springs[base + 1] = support.stiffness_kN_m * 1000.0
            else:
                fixed.add(base + 1)
            if self.geometry.torsion_restraintee_aux_appuis:
                fixed.add(base + 3)
        return sorted(fixed), springs

    def solve(self, load: LoadCase) -> BeamSolution:
        """Resout un cas de charge et retourne les diagrammes complets."""
        n_dof = len(self.nodes) * DOF_PER_NODE
        K = np.zeros((n_dof, n_dof), dtype=float)
        F = np.zeros(n_dof, dtype=float)
        element_loads: list[np.ndarray] = []
        element_stiffness: list[np.ndarray] = []

        for i, j in self.elements:
            length = self.nodes[j] - self.nodes[i]
            ke = self._element_stiffness(length)
            fe = self._equivalent_load(load, int(i), int(j))
            dofs = np.array(
                [4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3, 4 * j, 4 * j + 1, 4 * j + 2, 4 * j + 3],
                dtype=int,
            )
            for a, ga in enumerate(dofs):
                F[ga] += fe[a]
                for b, gb in enumerate(dofs):
                    K[ga, gb] += ke[a, b]
            element_stiffness.append(ke)
            element_loads.append(fe)

        fixed, springs = self._constraints()
        for dof, stiffness in springs.items():
            K[dof, dof] += stiffness
        free = [d for d in range(n_dof) if d not in fixed]
        if not free:
            raise ValueError("Aucun degre de liberte libre")
        try:
            disp = np.zeros(n_dof, dtype=float)
            disp[free] = dense_solve(K[np.ix_(free, free)], F[free], assume_a="sym", check_finite=False)
        except Exception as exc:  # matrice singuliere, appuis incoherents
            raise ValueError(f"Resolution impossible (verifier appuis/raideurs) : {exc}") from exc

        reactions_vector = K @ disp - F
        reactions: list[dict[str, float]] = []
        for support in self.geometry.supports:
            node = int(np.argmin(np.abs(self.nodes - support.x_m)))
            base = node * DOF_PER_NODE
            ry = float(reactions_vector[base + 1]) if base + 1 in fixed else float(springs.get(base + 1, 0.0) * disp[base + 1])
            reactions.append(
                {
                    "support": support.index,
                    "x_m": support.x_m,
                    "Ry_kN": ry / 1000.0,
                    "Rx_kN": float(reactions_vector[base]) / 1000.0 if base in fixed else 0.0,
                    "M_kNm": float(reactions_vector[base + 2]) / 1000.0 if base + 2 in fixed else 0.0,
                    "T_kNm": float(reactions_vector[base + 3]) / 1000.0 if base + 3 in fixed else 0.0,
                }
            )

        # Echantillonnage des efforts : 5 points par element
        sample_x: list[float] = []
        sample_N: list[float] = []
        sample_V: list[float] = []
        sample_M: list[float] = []
        sample_T: list[float] = []
        sample_w: list[float] = []
        sample_theta: list[float] = []
        for el, (i, j) in enumerate(self.elements):
            i, j = int(i), int(j)
            length = self.nodes[j] - self.nodes[i]
            dofs = [4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3, 4 * j, 4 * j + 1, 4 * j + 2, 4 * j + 3]
            d_e = disp[dofs]
            fe = element_stiffness[el] @ d_e - element_loads[el]
            n1, v1, m1, t1 = fe[0], fe[1], fe[2], fe[3]
            for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
                x_local = fraction * length
                xi = fraction
                h1, h2, h3, h4 = self._hermite(xi, length)
                w = h1 * d_e[1] + h2 * d_e[2] + h3 * d_e[5] + h4 * d_e[6]
                theta = (
                    (-6.0 * xi + 6.0 * xi**2) / length * d_e[1]
                    + (1.0 - 4.0 * xi + 3.0 * xi**2) * d_e[2]
                    + (6.0 * xi - 6.0 * xi**2) / length * d_e[5]
                    + (-2.0 * xi + 3.0 * xi**2) * d_e[6]
                )
                sample_x.append(self.nodes[i] + x_local)
                sample_N.append(-n1 - load.qx_N_m * x_local)
                sample_V.append(-v1 - load.qy_N_m * x_local)
                sample_M.append(-m1 + v1 * x_local + load.qy_N_m * x_local**2 / 2.0)
                sample_T.append(-t1)
                sample_w.append(w)
                sample_theta.append(theta)

        return BeamSolution(
            x_m=np.array(sample_x),
            N_N=np.array(sample_N),
            V_N=np.array(sample_V),
            M_Nm=np.array(sample_M),
            T_Nm=np.array(sample_T),
            w_m=np.array(sample_w),
            theta_rad=np.array(sample_theta),
            reactions=reactions,
        )
