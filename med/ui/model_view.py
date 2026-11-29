"""Vue graphique du modele avec deplacement interactif du palan."""

from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget

from med.core.models import MonorailProject
from med.viz.plots import plot_model


class ModelView(QWidget):
    """Visualisation longitudinale et position du palan."""

    positionChanged = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: MonorailProject | None = None
        self._figure = plot_model(self._placeholder_project())
        self._canvas = FigureCanvasQTAgg(self._figure)
        self._canvas.setMinimumHeight(260)
        toolbar = NavigationToolbar2QT(self._canvas, self)

        self._slider = QSlider()
        self._slider.setOrientation(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 1000)
        self._slider.valueChanged.connect(self._on_slider)
        self._position_label = QLabel("x = 0.00 m")

        slider_layout = QHBoxLayout()
        slider_layout.addWidget(QLabel("Position du palan"))
        slider_layout.addWidget(self._slider, 1)
        slider_layout.addWidget(self._position_label)

        layout = QVBoxLayout(self)
        layout.addWidget(toolbar)
        layout.addWidget(self._canvas, 1)
        layout.addLayout(slider_layout)

    @staticmethod
    def _placeholder_project() -> MonorailProject:
        from med.core.models import Section
        from med.libraries.sections import SECTIONS

        return MonorailProject(section=SECTIONS.get("IPE 300", Section(
            name="Profil", h_mm=300, b_mm=150, tw_mm=7, tf_mm=11, A_mm2=5000,
            Iy_mm4=8e7, Iz_mm4=8e6, Wel_y_mm3=5e5, Wel_z_mm3=1e5,
            Wpl_y_mm3=6e5, Wpl_z_mm3=1.5e5, It_mm4=1e5, Iw_mm6=0, mass_kg_m=42,
        )))

    def set_project(self, project: MonorailProject) -> None:
        self._project = project
        self.redraw()

    def _on_slider(self, value: int) -> None:
        if self._project is None:
            return
        length = self._project.geometry.total_length_m
        position = length * value / 1000.0
        self._position_label.setText(f"x = {position:.2f} m")
        self.positionChanged.emit(position)
        self.redraw(position)

    def set_position(self, position_m: float) -> None:
        if self._project is None:
            return
        length = max(self._project.geometry.total_length_m, 1e-6)
        self._slider.blockSignals(True)
        self._slider.setValue(round(position_m / length * 1000.0))
        self._slider.blockSignals(False)
        self._position_label.setText(f"x = {position_m:.2f} m")
        self.redraw(position_m)

    def redraw(self, position_m: float | None = None) -> None:
        if self._project is None:
            return
        old_figure = self._figure
        figure = plot_model(self._project, position_m or 0.0)
        self._figure = figure
        self._canvas.figure = figure
        self._canvas.draw_idle()
        if old_figure is not None and old_figure is not figure:
            old_figure.clear()
            plt.close(old_figure)
