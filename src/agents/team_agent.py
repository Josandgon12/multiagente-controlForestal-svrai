"""Definición del agente de intervención (TeamAgent) y sus acciones físicas."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from src.environment import CellState, GridWorld


class ActionType(str, Enum):
    """Acciones físicas disponibles para un equipo de intervención."""

    MOVE = "move"
    EXTINGUISH = "extinguish"
    WAIT = "wait"


class AgentStatus(str, Enum):
    """Estado operativo del equipo de intervención."""

    ACTIVE = "active"
    DEPLETED = "depleted"


@dataclass(frozen=True)
class Action:
    """Representa una acción elegida por un agente en un paso de simulación."""

    action_type: ActionType
    target: tuple[int, int] | None = None


def chebyshev_distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    """Distancia de tablero (8 direcciones) entre dos coordenadas."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def step_towards(origin: tuple[int, int], dest: tuple[int, int], grid: GridWorld) -> tuple[int, int]:
    """Calcula la siguiente celda adyacente acercándose a dest dentro de los límites."""
    if origin == dest:
        return origin
    dx = 0 if dest[0] == origin[0] else (1 if dest[0] > origin[0] else -1)
    dy = 0 if dest[1] == origin[1] else (1 if dest[1] > origin[1] else -1)
    nx, ny = origin[0] + dx, origin[1] + dy
    if grid.in_bounds(nx, ny):
        return (nx, ny)
    return origin


@dataclass
class TeamAgent:
    """Agente que representa un equipo de intervención contra incendios."""

    agent_id: int
    pos: tuple[int, int]
    max_resources: int = 20
    vision_radius: int | None = None
    resources: int = field(init=False)
    status: AgentStatus = AgentStatus.ACTIVE
    target: tuple[int, int] | None = None
    known_fires: set[tuple[int, int]] = field(default_factory=set)
    moves_taken: int = 0
    extinguishes_done: int = 0

    def __post_init__(self) -> None:
        if self.max_resources < 0:
            raise ValueError("max_resources no puede ser negativo.")
        self.resources = self.max_resources
        if self.resources == 0:
            self.status = AgentStatus.DEPLETED

    def perceive(self, grid: GridWorld) -> set[tuple[int, int]]:
        """Actualiza las creencias locales sobre fuegos activos según vision_radius."""
        if self.vision_radius is None:
            self.known_fires = {(c.x, c.y) for c in grid.burning_cells()}
            return self.known_fires

        px, py = self.pos
        r = self.vision_radius
        for y in range(max(0, py - r), min(grid.height, py + r + 1)):
            for x in range(max(0, px - r), min(grid.width, px + r + 1)):
                cell = grid.get_cell(x, y)
                if cell.state == CellState.BURNING:
                    self.known_fires.add((x, y))
                else:
                    self.known_fires.discard((x, y))
        return self.known_fires

    def execute_action(self, action: Action, grid: GridWorld) -> bool:
        """Ejecuta una acción física sobre el GridWorld. Devuelve True si tuvo efecto válido."""
        if action.action_type == ActionType.WAIT:
            return True

        if action.action_type == ActionType.MOVE:
            if action.target is None or not grid.in_bounds(*action.target):
                return False
            if chebyshev_distance(self.pos, action.target) > 1:
                return False
            if action.target != self.pos:
                self.pos = action.target
                self.moves_taken += 1
            return True

        if action.action_type == ActionType.EXTINGUISH:
            if self.resources <= 0 or action.target is None:
                return False
            if not grid.in_bounds(*action.target):
                return False
            if chebyshev_distance(self.pos, action.target) > 1:
                return False
            extinguished = grid.extinguish(*action.target)
            if extinguished:
                self.resources -= 1
                self.extinguishes_done += 1
                self.known_fires.discard(action.target)
                if self.target == action.target:
                    self.target = None
                if self.resources == 0:
                    self.status = AgentStatus.DEPLETED
                return True
            return False

        return False
