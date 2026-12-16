"""Arquitectura de coordinación distribuida mediante intercambio de mensajes y pujas."""

from __future__ import annotations

import random

from src.agents import (
    Action,
    ActionType,
    AgentStatus,
    ClaimMsg,
    ObservationMsg,
    TeamAgent,
    chebyshev_distance,
    step_towards,
)
from src.environment import CellState, GridWorld

from .base import DecisionArchitecture


class DistributedArchitecture(DecisionArchitecture):
    """Los equipos comparten observaciones y negocian objetivos sin coordinador central."""

    name: str = "distributed"

    def __init__(self, comm_radius: int | None = None) -> None:
        self.comm_radius = comm_radius
        self.messages_sent: int = 0
        self._cleared_memory: dict[int, set[tuple[int, int]]] = {}

    def _can_communicate(self, a: TeamAgent, b: TeamAgent) -> bool:
        if a.agent_id == b.agent_id:
            return False
        if self.comm_radius is None:
            return True
        return chebyshev_distance(a.pos, b.pos) <= self.comm_radius

    def _share_observations(self, agents: list[TeamAgent], grid: GridWorld) -> None:
        """Fase 1 de comunicación: intercambio de focos activos y apagados."""
        outbox: list[ObservationMsg] = []
        for agent in agents:
            mem = self._cleared_memory.setdefault(agent.agent_id, set())
            # Si el agente ve directamente un fuego activo, deja de estar en cleared_memory
            mem.difference_update(agent.known_fires)

            # Celdas que este agente puede confirmar como no ardiendo dentro de su rango
            cleared: set[tuple[int, int]] = set()
            if agent.vision_radius is not None:
                px, py = agent.pos
                r = agent.vision_radius
                for y in range(max(0, py - r), min(grid.height, py + r + 1)):
                    for x in range(max(0, px - r), min(grid.width, px + r + 1)):
                        if grid.get_cell(x, y).state != CellState.BURNING:
                            cleared.add((x, y))
            else:
                cleared = {
                    (c.x, c.y)
                    for c in grid.iter_cells()
                    if c.state != CellState.BURNING
                }

            mem.update(cleared)
            outbox.append(
                ObservationMsg(
                    sender_id=agent.agent_id,
                    sender_pos=agent.pos,
                    known_fires=frozenset(agent.known_fires),
                    cleared_fires=frozenset(cleared),
                )
            )

        agent_by_id = {a.agent_id: a for a in agents}
        for msg in outbox:
            sender = agent_by_id[msg.sender_id]
            for receiver in agents:
                if not self._can_communicate(sender, receiver):
                    continue
                self.messages_sent += 1
                recv_mem = self._cleared_memory.setdefault(receiver.agent_id, set())
                recv_mem.update(msg.cleared_fires)
                new_fires = msg.known_fires - recv_mem
                receiver.known_fires.update(new_fires)
                receiver.known_fires.difference_update(recv_mem)

    def _negotiate_targets(self, agents: list[TeamAgent], grid: GridWorld) -> None:
        """Fase 2 de comunicación: protocolo descentralizado de pujas (ClaimMsg)."""
        active_agents = [
            a for a in agents if a.status == AgentStatus.ACTIVE and a.resources > 0
        ]
        for agent in agents:
            agent.target = None

        if not active_agents:
            return

        unassigned = {a.agent_id: a for a in active_agents}
        claimed_by_others: dict[int, set[tuple[int, int]]] = {
            a.agent_id: set() for a in active_agents
        }

        # Rondas iterativas de puja hasta asignar todos los agentes o agotar focos
        for _ in range(len(active_agents)):
            if not unassigned:
                break

            claims: list[ClaimMsg] = []
            for agent_id, agent in unassigned.items():
                candidates = agent.known_fires - claimed_by_others[agent_id]
                if not candidates:
                    continue

                def _fire_cost(coord: tuple[int, int]) -> tuple[float, int, int]:
                    d = chebyshev_distance(agent.pos, coord)
                    val = max(0.5, grid.get_cell(coord[0], coord[1]).value)
                    return (d / val, coord[1], coord[0])

                best_fire = min(candidates, key=_fire_cost)
                cost = _fire_cost(best_fire)[0]
                claims.append(ClaimMsg(sender_id=agent_id, target=best_fire, cost=cost))

            if not claims:
                break

            # Contar difusión de mensajes de puja entre agentes comunicables
            for claim in claims:
                sender = unassigned[claim.sender_id]
                for peer in active_agents:
                    if self._can_communicate(sender, peer):
                        self.messages_sent += 1

            # Agrupar pujas por celda objetivo y resolver conflictos (menor coste, luego menor ID)
            claims_by_target: dict[tuple[int, int], list[ClaimMsg]] = {}
            for claim in claims:
                claims_by_target.setdefault(claim.target, []).append(claim)

            winners_this_round: list[tuple[int, tuple[int, int]]] = []
            for target, target_claims in claims_by_target.items():
                winner = min(target_claims, key=lambda c: (c.cost, c.sender_id))
                winners_this_round.append((winner.sender_id, target))

            for winner_id, target in winners_this_round:
                winner_agent = unassigned.pop(winner_id)
                winner_agent.target = target
                # Los agentes comunicables marcan este foco como ya asignado
                for peer_id, peer_agent in unassigned.items():
                    if self._can_communicate(winner_agent, peer_agent):
                        claimed_by_others[peer_id].add(target)

    def coordinate(
        self,
        agents: list[TeamAgent],
        grid: GridWorld,
        step: int,
        rng: random.Random,
    ) -> None:
        self._share_observations(agents, grid)
        self._negotiate_targets(agents, grid)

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
            return Action(ActionType.WAIT)

        next_pos = step_towards(agent.pos, target, grid)
        return Action(ActionType.MOVE, target=next_pos)
