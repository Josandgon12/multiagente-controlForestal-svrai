"""Motor de simulación discreto con ciclo de 5 fases."""

from __future__ import annotations

import random
from typing import Callable

from src.agents import ActionType, TeamAgent
from src.architectures import DecisionArchitecture
from src.environment import FireModel, GridWorld
from src.metrics import MetricsCollector, SimulationSummary

StepCallback = Callable[[int, GridWorld, list[TeamAgent]], None]


class SimulationEngine:
    """Orquesta el ciclo de simulación separando entorno, agentes y arquitectura."""

    def __init__(
        self,
        grid: GridWorld,
        fire_model: FireModel,
        agents: list[TeamAgent],
        architecture: DecisionArchitecture,
        max_steps: int = 120,
        agent_rng: random.Random | None = None,
        fire_spread_interval: int = 1,
        scheduled_fires: dict[int, list[tuple[int, int]]] | None = None,
    ) -> None:
        if fire_spread_interval < 1:
            raise ValueError("fire_spread_interval debe ser >= 1.")
        self.grid = grid
        self.fire_model = fire_model
        self.agents = agents
        self.architecture = architecture
        self.max_steps = max_steps
        self.agent_rng = agent_rng if agent_rng is not None else random.Random()
        self.fire_spread_interval = fire_spread_interval
        self.scheduled_fires = scheduled_fires or {}
        self.collector = MetricsCollector(
            architecture_name=architecture.name,
            total_combustible=grid.total_combustible_cells(),
            total_combustible_value=grid.total_combustible_value(),
        )

    def _has_pending_scheduled_fires(self, current_step: int) -> bool:
        return any(s > current_step for s in self.scheduled_fires)

    def run(self, on_step: StepCallback | None = None) -> SimulationSummary:
        """Ejecuta la simulación hasta contener el fuego o alcanzar max_steps."""
        if on_step is not None:
            on_step(0, self.grid, self.agents)

        steps_run = 0
        for step in range(1, self.max_steps + 1):
            # 0. Oleadas programadas de nuevos focos
            if step in self.scheduled_fires:
                for fx, fy in self.scheduled_fires[step]:
                    self.grid.ignite(fx, fy)

            if not self.grid.burning_cells() and not self._has_pending_scheduled_fires(step):
                break

            # 1. Percepción
            for agent in self.agents:
                agent.perceive(self.grid)

            # 2. Comunicación y coordinación
            self.architecture.coordinate(self.agents, self.grid, step, self.agent_rng)

            # 3. Decisión y acción (orden barajado para evitar sesgo por ID)
            order = list(self.agents)
            self.agent_rng.shuffle(order)
            for agent in order:
                action = self.architecture.decide(agent, self.grid, self.agent_rng)
                executed = agent.execute_action(action, self.grid)
                if executed and action.action_type == ActionType.EXTINGUISH:
                    self.collector.record_intervention(step)

            # 4. Propagación del fuego (solo cada fire_spread_interval pasos)
            if step % self.fire_spread_interval == 0:
                self.fire_model.step()

            # 5. Registro de métricas y callback visual
            self.collector.record_step(step, self.grid, self.agents)
            steps_run = step
            if on_step is not None:
                on_step(step, self.grid, self.agents)

            if not self.grid.burning_cells() and not self._has_pending_scheduled_fires(step):
                break

        return self.collector.summarize(self.grid, self.agents, steps_run)
