"""Definición del entorno bidimensional GridWorld para la simulación de incendios."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterator


class CellState(str, Enum):
    """Estados posibles de una celda respecto al fuego."""

    INTACT = "intact"
    BURNING = "burning"
    BURNED = "burned"


class TerrainType(str, Enum):
    """Tipos de cobertura vegetal / terreno de una celda."""

    DENSE_FOREST = "dense_forest"
    SHRUBLAND = "shrubland"
    GRASSLAND = "grassland"
    NON_COMBUSTIBLE = "non_combustible"


@dataclass(frozen=True)
class TerrainProperties:
    """Propiedades físicas abstractas asociadas a cada tipo de terreno."""

    base_ignition_prob: float
    initial_fuel: int
    default_value: float = 1.0


DEFAULT_TERRAIN_PROPERTIES: dict[TerrainType, TerrainProperties] = {
    TerrainType.DENSE_FOREST: TerrainProperties(base_ignition_prob=0.35, initial_fuel=5, default_value=2.0),
    TerrainType.SHRUBLAND: TerrainProperties(base_ignition_prob=0.45, initial_fuel=3, default_value=1.5),
    TerrainType.GRASSLAND: TerrainProperties(base_ignition_prob=0.55, initial_fuel=2, default_value=1.0),
    TerrainType.NON_COMBUSTIBLE: TerrainProperties(base_ignition_prob=0.0, initial_fuel=0, default_value=0.0),
}


@dataclass
class Cell:
    """Representa una celda individual dentro del GridWorld."""

    x: int
    y: int
    terrain: TerrainType = TerrainType.DENSE_FOREST
    state: CellState = CellState.INTACT
    fuel: int = 5
    moisture: float = 0.2
    cooldown: int = 0
    value: float = 1.0

    @property
    def is_combustible(self) -> bool:
        """Indica si la celda puede arder."""
        return self.terrain != TerrainType.NON_COMBUSTIBLE and self.fuel > 0

    @property
    def is_burning(self) -> bool:
        """Indica si la celda está ardiendo actualmente."""
        return self.state == CellState.BURNING


class GridWorld:
    """Entorno bidimensional discreto basado en cuadrícula."""

    def __init__(
        self,
        width: int,
        height: int,
        default_terrain: TerrainType = TerrainType.DENSE_FOREST,
        default_moisture: float = 0.2,
        moore_neighborhood: bool = True,
    ) -> None:
        if width <= 0 or height <= 0:
            raise ValueError("Las dimensiones del GridWorld deben ser positivas.")
        if not 0.0 <= default_moisture <= 1.0:
            raise ValueError("La humedad debe estar en el intervalo [0.0, 1.0].")

        self.width = width
        self.height = height
        self.moore_neighborhood = moore_neighborhood

        props = DEFAULT_TERRAIN_PROPERTIES[default_terrain]
        self._grid: list[list[Cell]] = [
            [
                Cell(
                    x=x,
                    y=y,
                    terrain=default_terrain,
                    state=CellState.INTACT,
                    fuel=props.initial_fuel,
                    moisture=default_moisture,
                    value=props.default_value,
                )
                for x in range(width)
            ]
            for y in range(height)
        ]

    def in_bounds(self, x: int, y: int) -> bool:
        """Comprueba si la coordenada (x, y) está dentro del mapa."""
        return 0 <= x < self.width and 0 <= y < self.height

    def get_cell(self, x: int, y: int) -> Cell:
        """Devuelve la celda en la posición (x, y)."""
        if not self.in_bounds(x, y):
            raise IndexError(f"Coordenada fuera de límites: ({x}, {y})")
        return self._grid[y][x]

    def set_terrain(self, x: int, y: int, terrain: TerrainType, moisture: float | None = None) -> None:
        """Configura el tipo de terreno (y opcionalmente la humedad) de una celda."""
        cell = self.get_cell(x, y)
        props = DEFAULT_TERRAIN_PROPERTIES[terrain]
        cell.terrain = terrain
        cell.fuel = props.initial_fuel
        cell.value = props.default_value
        if moisture is not None:
            if not 0.0 <= moisture <= 1.0:
                raise ValueError("La humedad debe estar en [0.0, 1.0].")
            cell.moisture = moisture

    def set_cell_value(self, x: int, y: int, value: float) -> None:
        """Asigna un peso de prioridad/valor a una celda concreta."""
        if value < 0.0:
            raise ValueError("El valor de la celda no puede ser negativo.")
        self.get_cell(x, y).value = value

    def total_combustible_value(self) -> float:
        """Suma el valor total de todas las celdas combustibles del mapa."""
        return sum(c.value for c in self.iter_cells() if c.terrain != TerrainType.NON_COMBUSTIBLE)

    def iter_cells(self) -> Iterator[Cell]:
        """Itera sobre todas las celdas del mapa por filas."""
        for row in self._grid:
            yield from row

    def neighbors(self, x: int, y: int) -> list[Cell]:
        """Devuelve las celdas vecinas según vecindad de Moore (8) o Von Neumann (4)."""
        if not self.in_bounds(x, y):
            raise IndexError(f"Coordenada fuera de límites: ({x}, {y})")

        if self.moore_neighborhood:
            deltas = [
                (-1, -1), (0, -1), (1, -1),
                (-1, 0),           (1, 0),
                (-1, 1),  (0, 1),  (1, 1),
            ]
        else:
            deltas = [(0, -1), (-1, 0), (1, 0), (0, 1)]

        result: list[Cell] = []
        for dx, dy in deltas:
            nx, ny = x + dx, y + dy
            if self.in_bounds(nx, ny):
                result.append(self._grid[ny][nx])
        return result

    def ignite(self, x: int, y: int) -> bool:
        """Inicia fuego en la celda (x, y) si es combustible y está intacta."""
        cell = self.get_cell(x, y)
        if cell.state == CellState.INTACT and cell.is_combustible and cell.cooldown == 0:
            cell.state = CellState.BURNING
            return True
        return False

    def extinguish(self, x: int, y: int, cooldown_steps: int = 2) -> bool:
        """Extingue una celda ardiendo devolviéndola a estado intacto con enfriamiento."""
        cell = self.get_cell(x, y)
        if cell.state == CellState.BURNING:
            cell.state = CellState.INTACT
            cell.cooldown = max(0, cooldown_steps)
            return True
        return False

    def burning_cells(self) -> list[Cell]:
        """Devuelve la lista de celdas que están ardiendo actualmente."""
        return [cell for cell in self.iter_cells() if cell.state == CellState.BURNING]

    def count_by_state(self) -> dict[CellState, int]:
        """Cuenta cuántas celdas hay en cada estado."""
        counts = {state: 0 for state in CellState}
        for cell in self.iter_cells():
            counts[cell.state] += 1
        return counts

    def total_combustible_cells(self) -> int:
        """Cuenta las celdas que no son terreno no combustible."""
        return sum(1 for cell in self.iter_cells() if cell.terrain != TerrainType.NON_COMBUSTIBLE)
