"""Arquitectura de coordinación centralizada mediante agente coordinador."""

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


class CentralizedCoordinator:
    """Mantiene una vista agregada de los focos y asigna tareas disjuntas a los equipos."""

    def __init__(self) -> None:
        self.known_fires: set[tuple[int, int]] = set()

    def update_beliefs(self, agents: list[TeamAgent], grid: GridWorld) -> None:
        """Fusiona las observaciones de los equipos y descarta focos ya apagados."""
        for agent in agents:
            self.known_fires.update(agent.known_fires)

        # Eliminar focos que ya no arden (confirmados por vista global o por agentes cercanos)
        to_remove: list[tuple[int, int]] = []
        for fx, fy in self.known_fires:
            cell = grid.get_cell(fx, fy)
            if cell.state != CellState.BURNING:
                # Si algún agente tiene visión global o está dentro de su radio, lo confirma apagado
                confirmed = any(
                    a.vision_radius is None or chebyshev_distance(a.pos, (fx, fy)) <= a.vision_radius
                    for a in agents
                )
                if confirmed:
                    to_remove.append((fx, fy))

        for pos in to_remove:
            self.known_fires.discard(pos)

    def assign_tasks(self, agents: list[TeamAgent], grid: GridWorld) -> None:
        """Asigna focos disjuntos a agentes activos minimizando coste (distancia / valor)."""
        active_agents = [
            a for a in agents if a.status == AgentStatus.ACTIVE and a.resources > 0
        ]
        for agent in agents:
            if agent not in active_agents:
                agent.target = None

        if not active_agents or not self.known_fires:
            for agent in active_agents:
                agent.target = None
            return

        # Generar todos los pares (coste, y, x, agent_id) y asignar 1-a-1 sin solapamiento
        candidates: list[tuple[float, int, int, int]] = []
        agent_by_id = {a.agent_id: a for a in active_agents}

        for agent in active_agents:
            for fx, fy in self.known_fires:
                dist = chebyshev_distance(agent.pos, (fx, fy))
                cell_value = max(0.5, grid.get_cell(fx, fy).value)
                cost = dist / cell_value
                candidates.append((cost, fy, fx, agent.agent_id))

        candidates.sort()

        assigned_agents: set[int] = set()
        assigned_fires: set[tuple[int, int]] = set()

        for _, fy, fx, agent_id in candidates:
            if agent_id in assigned_agents or (fx, fy) in assigned_fires:
                continue
            agent_by_id[agent_id].target = (fx, fy)
            assigned_agents.add(agent_id)
            assigned_fires.add((fx, fy))
            if len(assigned_agents) == len(active_agents):
                break

        # Agentes sin foco asignado (cuando hay más agentes que focos conocidos)
        for agent in active_agents:
            if agent.agent_id not in assigned_agents:
                agent.target = None


class CentralizedArchitecture(DecisionArchitecture):
    """Arquitectura centralizada: el coordinador asigna objetivos y los equipos los ejecutan."""

    name: str = "centralized"

    def __init__(self) -> None:
        self.coordinator = CentralizedCoordinator()

    def coordinate(
        self,
        agents: list[TeamAgent],
        grid: GridWorld,
        step: int,
        rng: random.Random,
    ) -> None:
        self.coordinator.update_beliefs(agents, grid)
        self.coordinator.assign_tasks(agents, grid)

    def decide(
        self,
        agent: TeamAgent,
        grid: GridWorld,
        rng: random.Random,
    ) -> Action:
        if agent.status == AgentStatus.DEPLETED or agent.resources <= 0:
            agent.target = None
            return Action(ActionType.WAIT)

        target = agent.target
        if target is None:
            # Si tiene visión local y no hay focos conocidos, patrulla; si no, espera en reserva
            if agent.vision_radius is not None:
                neighbors = grid.neighbors(*agent.pos)
                if neighbors:
                    chosen = rng.choice(neighbors)
                    return Action(ActionType.MOVE, target=(chosen.x, chosen.y))
            return Action(ActionType.WAIT)

        tx, ty = target
        if chebyshev_distance(agent.pos, target) <= 1:
            if grid.get_cell(tx, ty).state == CellState.BURNING:
                return Action(ActionType.EXTINGUISH, target=target)
            # El foco ya se apagó durante este mismo turno
            return Action(ActionType.WAIT)

        next_pos = step_towards(agent.pos, target, grid)
        return Action(ActionType.MOVE, target=next_pos)
