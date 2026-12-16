"""Arquitectura reactiva independiente (baseline experimental)."""

from __future__ import annotations

import random

from src.agents import (
    Action,
    ActionType,
    AgentStatus,
    TeamAgent,
    chebyshev_distance,
    step_towards,
)
from src.environment import CellState, GridWorld

from .base import DecisionArchitecture


class ReactiveArchitecture(DecisionArchitecture):
    """Los equipos actúan de forma independiente según reglas locales sin coordinación."""

    name: str = "reactive"

    def decide(
        self,
        agent: TeamAgent,
        grid: GridWorld,
        rng: random.Random,
    ) -> Action:
        if agent.status == AgentStatus.DEPLETED or agent.resources <= 0:
            agent.target = None
            return Action(ActionType.WAIT)

        # 1. Si la celda actual arde, extinguirla prioritariamente
        px, py = agent.pos
        if grid.get_cell(px, py).state == CellState.BURNING:
            agent.target = (px, py)
            return Action(ActionType.EXTINGUISH, target=(px, py))

        # 2. Si alguna celda adyacente arde, extinguirla (desempate determinista por (y, x))
        burning_neighbors = [
            (n.x, n.y) for n in grid.neighbors(px, py) if n.state == CellState.BURNING
        ]
        if burning_neighbors:
            target = min(burning_neighbors, key=lambda c: (c[1], c[0]))
            agent.target = target
            return Action(ActionType.EXTINGUISH, target=target)

        # 3. Si conoce fuegos activos, dirigirse al más cercano
        if agent.known_fires:
            best_fire = min(
                agent.known_fires,
                key=lambda c: (chebyshev_distance(agent.pos, c), c[1], c[0]),
            )
            agent.target = best_fire
            next_pos = step_towards(agent.pos, best_fire, grid)
            return Action(ActionType.MOVE, target=next_pos)

        # 4. Sin fuegos conocidos: esperar (si visión global) o patrullar aleatoriamente
        agent.target = None
        if agent.vision_radius is None:
            return Action(ActionType.WAIT)

        neighbors = grid.neighbors(px, py)
        if not neighbors:
            return Action(ActionType.WAIT)
        chosen = rng.choice(neighbors)
        return Action(ActionType.MOVE, target=(chosen.x, chosen.y))
