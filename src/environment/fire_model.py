"""Modelo probabilístico simplificado de propagación del fuego."""

from __future__ import annotations

import random

from .grid import DEFAULT_TERRAIN_PROPERTIES, Cell, CellState, GridWorld


class FireModel:
    """Gestiona la evolución temporal del incendio sobre un GridWorld."""

    def __init__(
        self,
        grid: GridWorld,
        rng: random.Random | None = None,
        wind_bias: tuple[float, float] = (0.0, 0.0),
    ) -> None:
        self.grid = grid
        self.rng = rng if rng is not None else random.Random()
        self.wind_bias = wind_bias

    def ignition_probability(self, source: Cell, target: Cell) -> float:
        """Calcula la probabilidad de que el fuego salte de source a target."""
        if target.state != CellState.INTACT or not target.is_combustible or target.cooldown > 0:
            return 0.0

        props = DEFAULT_TERRAIN_PROPERTIES[target.terrain]
        prob = props.base_ignition_prob * (1.0 - target.moisture)

        # Factor direccional opcional del viento (producto escalar normalizado sencillo)
        wx, wy = self.wind_bias
        if wx != 0.0 or wy != 0.0:
            dx = target.x - source.x
            dy = target.y - source.y
            norm = (dx * dx + dy * dy) ** 0.5
            if norm > 0:
                alignment = (dx * wx + dy * wy) / norm
                prob *= max(0.2, 1.0 + 0.5 * alignment)

        return min(1.0, max(0.0, prob))

    def step(self) -> dict[str, int]:
        """Avanza un paso discreto la propagación y el consumo de combustible."""
        # 1. Reducir cooldown en celdas intactas enfriándose
        for cell in self.grid.iter_cells():
            if cell.state == CellState.INTACT and cell.cooldown > 0:
                cell.cooldown -= 1

        # 2. Capturar celdas ardiendo al inicio del paso (actualización síncrona)
        currently_burning = self.grid.burning_cells()
        cells_to_ignite: set[tuple[int, int]] = set()
        newly_burned = 0

        for source in currently_burning:
            for neighbor in self.grid.neighbors(source.x, source.y):
                if (neighbor.x, neighbor.y) in cells_to_ignite:
                    continue
                prob = self.ignition_probability(source, neighbor)
                if prob > 0.0 and self.rng.random() < prob:
                    cells_to_ignite.add((neighbor.x, neighbor.y))

            # 3. Consumir combustible de la celda que estaba ardiendo
            source.fuel -= 1
            if source.fuel <= 0:
                source.fuel = 0
                source.state = CellState.BURNED
                newly_burned += 1

        # 4. Aplicar nuevas igniciones al final del paso
        for x, y in cells_to_ignite:
            self.grid.get_cell(x, y).state = CellState.BURNING

        return {
            "new_ignitions": len(cells_to_ignite),
            "newly_burned": newly_burned,
        }
