"""Recolección objetiva de métricas por paso y resumen de ejecución."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

from src.agents import AgentStatus, TeamAgent
from src.environment import CellState, GridWorld


@dataclass(frozen=True)
class StepMetrics:
    """Instantánea de métricas al finalizar un paso de simulación."""

    step: int
    intact_cells: int
    burning_cells: int
    burned_cells: int
    active_agents: int
    total_resources_left: int
    redundant_targeting_agents: int


@dataclass(frozen=True)
class SimulationSummary:
    """Resumen agregado de una ejecución completa de simulación."""

    architecture: str
    steps_run: int
    contained: bool
    time_to_first_intervention: int | None
    time_to_containment: int | None
    burned_cells: int
    burning_cells_end: int
    affected_cells: int
    total_combustible: int
    affected_pct: float
    weighted_damage: float
    weighted_damage_pct: float
    fires_extinguished: int
    total_moves: int
    resources_used: int
    redundant_targeting_steps: int
    assignment_efficiency: float

    def to_dict(self) -> dict[str, object]:
        """Convierte el resumen a diccionario plano (apto para pandas/CSV)."""
        return asdict(self)


class MetricsCollector:
    """Registra la evolución paso a paso y calcula las métricas finales."""

    def __init__(
        self,
        architecture_name: str,
        total_combustible: int,
        total_combustible_value: float = 1.0,
    ) -> None:
        self.architecture_name = architecture_name
        self.total_combustible = max(1, total_combustible)
        self.total_combustible_value = max(1.0, total_combustible_value)
        self.history: list[StepMetrics] = []
        self.time_to_first_intervention: int | None = None
        self.redundant_targeting_steps: int = 0

    def record_intervention(self, step: int) -> None:
        """Registra el primer paso en que se realiza una extinción."""
        if self.time_to_first_intervention is None:
            self.time_to_first_intervention = step

    def record_step(self, step: int, grid: GridWorld, agents: list[TeamAgent]) -> StepMetrics:
        """Captura el estado del entorno y los agentes al final del paso."""
        counts = grid.count_by_state()
        active_agents = sum(1 for a in agents if a.status == AgentStatus.ACTIVE)
        resources_left = sum(a.resources for a in agents)

        # Contar cuántos agentes extra apuntan a un mismo objetivo (duplicidad)
        targets = [a.target for a in agents if a.target is not None and a.status == AgentStatus.ACTIVE]
        target_counts = Counter(targets)
        redundant = sum(count - 1 for count in target_counts.values() if count > 1)
        self.redundant_targeting_steps += redundant

        metrics = StepMetrics(
            step=step,
            intact_cells=counts[CellState.INTACT],
            burning_cells=counts[CellState.BURNING],
            burned_cells=counts[CellState.BURNED],
            active_agents=active_agents,
            total_resources_left=resources_left,
            redundant_targeting_agents=redundant,
        )
        self.history.append(metrics)
        return metrics

    def summarize(self, grid: GridWorld, agents: list[TeamAgent], steps_run: int) -> SimulationSummary:
        """Calcula el resumen final de la simulación."""
        counts = grid.count_by_state()
        burned = counts[CellState.BURNED]
        burning_end = counts[CellState.BURNING]
        affected = burned + burning_end
        contained = burning_end == 0

        fires_extinguished = sum(a.extinguishes_done for a in agents)
        total_moves = sum(a.moves_taken for a in agents)
        denom = fires_extinguished + total_moves
        efficiency = (fires_extinguished / denom) if denom > 0 else 0.0

        weighted_damage = sum(
            c.value
            for c in grid.iter_cells()
            if c.state in (CellState.BURNED, CellState.BURNING)
        )

        return SimulationSummary(
            architecture=self.architecture_name,
            steps_run=steps_run,
            contained=contained,
            time_to_first_intervention=self.time_to_first_intervention,
            time_to_containment=steps_run if contained else None,
            burned_cells=burned,
            burning_cells_end=burning_end,
            affected_cells=affected,
            total_combustible=self.total_combustible,
            affected_pct=round(100.0 * affected / self.total_combustible, 2),
            weighted_damage=round(weighted_damage, 2),
            weighted_damage_pct=round(100.0 * weighted_damage / self.total_combustible_value, 2),
            fires_extinguished=fires_extinguished,
            total_moves=total_moves,
            resources_used=fires_extinguished,
            redundant_targeting_steps=self.redundant_targeting_steps,
            assignment_efficiency=round(efficiency, 4),
        )
