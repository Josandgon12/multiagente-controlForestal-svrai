"""Renderizado sencillo del GridWorld y equipos con Matplotlib."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

from src.agents import AgentStatus, TeamAgent
from src.environment import CellState, GridWorld, TerrainType

# Códigos enteros para el mapa de colores
_COLOR_NON_COMBUSTIBLE = 0
_COLOR_INTACT = 1
_COLOR_BURNING = 2
_COLOR_BURNED = 3

_CMAP = ListedColormap(["#9e9e9e", "#4caf50", "#ff5722", "#212121"])


class GridRenderer:
    """Visualiza paso a paso el estado del incendio y la posición de los equipos."""

    def __init__(self, pause_seconds: float = 0.12, show_targets: bool = True) -> None:
        self.pause_seconds = pause_seconds
        self.show_targets = show_targets
        self._fig: plt.Figure | None = None
        self._ax: plt.Axes | None = None

    def _grid_to_matrix(self, grid: GridWorld) -> np.ndarray:
        mat = np.zeros((grid.height, grid.width), dtype=int)
        for cell in grid.iter_cells():
            if cell.terrain == TerrainType.NON_COMBUSTIBLE:
                mat[cell.y, cell.x] = _COLOR_NON_COMBUSTIBLE
            elif cell.state == CellState.INTACT:
                mat[cell.y, cell.x] = _COLOR_INTACT
            elif cell.state == CellState.BURNING:
                mat[cell.y, cell.x] = _COLOR_BURNING
            else:
                mat[cell.y, cell.x] = _COLOR_BURNED
        return mat

    def draw(self, step: int, grid: GridWorld, agents: list[TeamAgent], interactive: bool = True) -> None:
        """Dibuja el estado actual en la figura de Matplotlib."""
        if self._fig is None or self._ax is None:
            if interactive:
                plt.ion()
            self._fig, self._ax = plt.subplots(figsize=(7, 7))

        ax = self._ax
        ax.clear()

        mat = self._grid_to_matrix(grid)
        ax.imshow(mat, cmap=_CMAP, vmin=0, vmax=3, origin="upper")

        # Dibujar cuadrícula sutil
        ax.set_xticks(np.arange(-0.5, grid.width, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, grid.height, 1), minor=True)
        ax.grid(which="minor", color="#ffffff", linestyle="-", linewidth=0.3, alpha=0.4)
        ax.tick_params(which="minor", bottom=False, left=False)

        # Marcar zonas críticas (valor >= 3.0)
        crit_x = [c.x for c in grid.iter_cells() if c.value >= 3.0]
        crit_y = [c.y for c in grid.iter_cells() if c.value >= 3.0]
        if crit_x:
            ax.scatter(crit_x, crit_y, marker="*", c="#ffd600", edgecolors="#212121", s=90, zorder=3, label="Zona crítica")

        # Dibujar agentes y sus objetivos actuales
        for agent in agents:
            x, y = agent.pos
            color = "#1e88e5" if agent.status == AgentStatus.ACTIVE else "#90caf9"
            ax.scatter(x, y, c=color, edgecolors="white", s=140, zorder=4)
            ax.text(x, y, str(agent.agent_id), color="white", fontsize=8, fontweight="bold", ha="center", va="center", zorder=5)

            if self.show_targets and agent.target is not None and agent.status == AgentStatus.ACTIVE:
                tx, ty = agent.target
                ax.plot([x, tx], [y, ty], linestyle="--", color="#1e88e5", linewidth=1.0, alpha=0.7, zorder=3)

        counts = grid.count_by_state()
        ax.set_title(
            f"Paso {step} | Ardiendo: {counts[CellState.BURNING]} | Quemadas: {counts[CellState.BURNED]}"
        )

        legend_handles = [
            Patch(facecolor="#4caf50", label="Intacta"),
            Patch(facecolor="#ff5722", label="Ardiendo"),
            Patch(facecolor="#212121", label="Quemada"),
            Patch(facecolor="#9e9e9e", label="No combustible"),
        ]
        ax.legend(handles=legend_handles, loc="upper right", fontsize=8, framealpha=0.85)

        if interactive:
            self._fig.canvas.draw()
            plt.pause(self.pause_seconds)

    def save_snapshot(self, path: str | Path) -> None:
        """Guarda la figura actual en un archivo de imagen."""
        if self._fig is None:
            return
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        self._fig.savefig(out, dpi=150, bbox_inches="tight")

    def close(self, keep_open: bool = False) -> None:
        """Cierra o mantiene abierta la ventana al finalizar."""
        if self._fig is None:
            return
        if keep_open:
            plt.ioff()
            plt.show()
        else:
            plt.close(self._fig)
            self._fig = None
            self._ax = None
