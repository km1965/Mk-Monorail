"""Graphiques Matplotlib (framework-independent, retourne des Figure)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # rendu sans fenetre, reutilisable en GUI et en rapport
import matplotlib.pyplot as plt
import numpy as np

from med.core.models import MonorailProject
from med.core.results import CalculationReport

_COLORS = {"beam": "#1f4e79", "support": "#7f6000", "hoist": "#c00000", "grid": "#d9d9d9"}


def plot_model(project: MonorailProject, hoist_position_m: float = 0.0) -> plt.Figure:
    """Vue longitudinale simplifiee du monorail."""
    fig, ax = plt.subplots(figsize=(10, 3.6), constrained_layout=True)
    length = project.geometry.total_length_m
    level = project.geometry.niveau_poutre_m
    height = project.section.h_mm / 1000.0

    ax.plot([0, length], [level, level], color=_COLORS["beam"], lw=2.2, label="Poutre")
    ax.plot([0, length], [level - height / 2, level - height / 2], color=_COLORS["beam"], lw=1.0)
    ax.plot([0, length], [level + height / 2, level + height / 2], color=_COLORS["beam"], lw=1.0)

    for support in project.geometry.supports:
        ax.plot([support.x_m, support.x_m], [0, level], color=_COLORS["support"], lw=3.0, alpha=0.7)
        ax.plot([support.x_m - 0.12, support.x_m + 0.12], [0, 0], color=_COLORS["support"], lw=5.0)
        ax.text(support.x_m, -0.18, f"A{support.index}", ha="center", va="top", fontsize=8)

    x = min(max(hoist_position_m, 0.0), length)
    ax.plot(x, level, marker="s", ms=10, color=_COLORS["hoist"], label="Palan")
    ax.plot([x, x], [level, level - 0.45], color=_COLORS["hoist"], lw=1.5)

    ax.set_xlim(-0.4, length + 0.4)
    ax.set_ylim(-0.5, level + 1.0)
    ax.set_xlabel("Abscisse x [m]")
    ax.set_ylabel("Altitude [m]")
    ax.set_title(f"Vue longitudinale - {project.metadata.name}")
    ax.grid(color=_COLORS["grid"], lw=0.6)
    ax.legend(loc="upper right", fontsize=8)
    return fig


def plot_diagrams(report: CalculationReport) -> plt.Figure:
    """Diagrammes N, V, M, T et deformee."""
    keys = [("M", "Moment fléchissant [kN*m]"), ("V", "Effort tranchant [kN]"),
            ("N", "Effort normal [kN]"), ("T", "Torsion [kN*m]"), ("W_ELS", "Flèche ELS [mm]")]
    fig, axes = plt.subplots(len(keys), 1, figsize=(10, 12), sharex=True, constrained_layout=True)
    for ax, (key, label) in zip(axes, keys):
        diagram = report.diagrams.get(key)
        if diagram is None:
            ax.text(0.5, 0.5, "Non disponible", ha="center", va="center")
            continue
        x = np.asarray(diagram.x, dtype=float)
        values = np.asarray(diagram.values, dtype=float)
        ax.plot(x, values, lw=1.6, color=_COLORS["beam"])
        ax.axhline(0.0, color="black", lw=0.8)
        ax.fill_between(x, 0.0, values, alpha=0.18, color=_COLORS["beam"])
        ax.set_ylabel(label)
        ax.grid(color=_COLORS["grid"], lw=0.6)
        ax.text(
            0.99,
            0.08,
            f"min {diagram.min:.2f} / max {diagram.max:.2f} {diagram.unit}",
            transform=ax.transAxes,
            ha="right",
            fontsize=8,
            bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "none"},
        )
    axes[-1].set_xlabel("Abscisse x [m]")
    fig.suptitle(f"Diagrammes - {report.project_name}")
    return fig


def plot_envelope(report: CalculationReport) -> plt.Figure:
    """Enveloppe des sollicitations en fonction de la position du palan."""
    rows = report.envelope.get("rows", [])
    fig, ax1 = plt.subplots(figsize=(10, 4.2), constrained_layout=True)
    if rows:
        x = [row["x_m"] for row in rows]
        ax1.plot(x, [row["M_max_kNm"] for row in rows], color=_COLORS["beam"], lw=1.8, label="|M| max [kN*m]")
        ax1.plot(x, [row["V_max_kN"] for row in rows], color=_COLORS["hoist"], lw=1.4, label="|V| max [kN]")
        critical = report.envelope.get("critical_position_m")
        ax1.axvline(critical, color="green", ls="--", lw=1.2, label=f"Position critique x={critical:.2f} m")
        ax1.set_xlabel("Position du palan x [m]")
        ax1.set_ylabel("Sollicitations")
        ax1.grid(color=_COLORS["grid"], lw=0.6)
        ax1.legend(fontsize=8)
    ax1.set_title("Enveloppe des sollicitations mobiles")
    return fig


def plot_position_sweep(report: CalculationReport) -> plt.Figure:
    """Demande relative et fleche en fonction de la position du palan.

    Courbe de lecture : elle ne recalcule rien et derive la demande de l'enveloppe
    deja produite par le moteur (resistance supposee constante le long de la poutre).
    """
    rows = report.envelope.get("rows", [])
    fig, ax = plt.subplots(figsize=(10, 3.6), constrained_layout=True)
    if rows:
        x = [float(row["x_m"]) for row in rows]
        demand = [max(abs(float(row["M_max_kNm"])), abs(float(row["M_min_kNm"]))) for row in rows]
        peak = max(demand) if demand else 0.0
        relative = [100.0 * value / peak for value in demand] if peak > 0 else [0.0] * len(rows)
        ax.plot(x, relative, color=_COLORS["beam"], lw=2.0, label="Demande relative [% du max]")
        ax.fill_between(x, 0.0, relative, color=_COLORS["beam"], alpha=0.15)
        critical = report.envelope.get("critical_position_m")
        if critical is not None:
            nearest = min(range(len(x)), key=lambda i: abs(x[i] - float(critical)))
            ax.axvline(float(critical), color="green", ls="--", lw=1.2,
                       label=f"Position critique x={float(critical):.2f} m")
            ax.plot(x[nearest], relative[nearest], marker="o", ms=7, color="green")
        ax2 = ax.twinx()
        ax2.plot(x, [float(row["fleche_mm"]) for row in rows], color=_COLORS["support"],
                 lw=1.2, ls="-.", label="Fleche enveloppe [mm]")
        ax2.set_ylabel("Fleche enveloppe [mm]", color=_COLORS["support"])
        ax.set_xlabel("Position du palan x [m]")
        ax.set_ylabel("Demande relative [%]")
        ax.grid(color=_COLORS["grid"], lw=0.6)
        lines = ax.get_lines() + ax2.get_lines()
        ax.legend(lines, [line.get_label() for line in lines], fontsize=8, loc="upper right")
        ax.text(
            0.01, 0.96,
            "Lecture : enveloppe existante, resistance supposee constante (aucun recalcul).",
            transform=ax.transAxes, va="top", fontsize=7, color="#555555",
        )
    ax.set_title("Parcours du palan - demande et fleche")
    return fig


def save_figure(fig: plt.Figure, path: str | Path, formats: tuple[str, ...] = ("png", "pdf"), dpi: int = 160) -> list[str]:
    """Exporte une figure en PNG et/ou PDF."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for fmt in formats:
        target = output.with_suffix(f".{fmt}")
        fig.savefig(target, dpi=dpi, bbox_inches="tight")
        written.append(str(target))
    return written
