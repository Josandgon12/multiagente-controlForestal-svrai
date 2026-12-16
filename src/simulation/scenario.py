"""Configuración de escenarios y construcción del entorno inicial."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from src.agents import TeamAgent
from src.environment import GridWorld, TerrainType


@dataclass
class ScenarioConfig:
    """Parámetros reproducibles que definen un escenario de incendio."""

    width: int = 20
    height: int = 20
    default_terrain: TerrainType = TerrainType.DENSE_FOREST
    default_moisture: float = 0.2
    moore_neighborhood: bool = True
    wind_bias: tuple[float, float] = (0.0, 0.0)
    initial_fires: list[tuple[int, int]] = field(default_factory=lambda: [(10, 10)])
    agent_positions: list[tuple[int, int]] = field(default_factory=lambda: [(2, 2), (17, 2), (10, 17)])
    max_resources: int = 25
    vision_radius: int | None = None
    max_steps: int = 120
    fire_spread_interval: int = 1
    fire_seed: int = 42
    agent_seed: int = 100
    map_seed: int | None = None
    terrain_mix: dict[str, float] = field(default_factory=dict)
    random_initial_fires: int = 0
    non_combustible_cells: list[tuple[int, int]] = field(default_factory=list)
    critical_cells: list[tuple[int, int]] = field(default_factory=list)
    critical_value: float = 5.0
    scheduled_fires: dict[int, list[tuple[int, int]]] = field(default_factory=dict)

    @classmethod
    def from_json(cls, path: str | Path) -> ScenarioConfig:
        """Carga una configuración de escenario desde un archivo JSON."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        raw_sched = data.get("scheduled_fires", {})
        scheduled = {int(k): [tuple(p) for p in v] for k, v in raw_sched.items()}
        return cls(
            width=data.get("width", 20),
            height=data.get("height", 20),
            default_terrain=TerrainType(data.get("default_terrain", "dense_forest")),
            default_moisture=data.get("default_moisture", 0.2),
            moore_neighborhood=data.get("moore_neighborhood", True),
            wind_bias=tuple(data.get("wind_bias", [0.0, 0.0])),  # type: ignore[arg-type]
            initial_fires=[tuple(p) for p in data.get("initial_fires", [[10, 10]])],
            agent_positions=[tuple(p) for p in data.get("agent_positions", [[2, 2], [17, 2], [10, 17]])],
            max_resources=data.get("max_resources", 25),
            vision_radius=data.get("vision_radius", None),
            max_steps=data.get("max_steps", 120),
            fire_spread_interval=data.get("fire_spread_interval", 1),
            fire_seed=data.get("fire_seed", 42),
            agent_seed=data.get("agent_seed", 100),
            map_seed=data.get("map_seed", None),
            terrain_mix=data.get("terrain_mix", {}),
            random_initial_fires=data.get("random_initial_fires", 0),
            non_combustible_cells=[tuple(p) for p in data.get("non_combustible_cells", [])],
            critical_cells=[tuple(p) for p in data.get("critical_cells", [])],
            critical_value=data.get("critical_value", 5.0),
            scheduled_fires=scheduled,
        )


def build_environment(config: ScenarioConfig) -> tuple[GridWorld, list[TeamAgent]]:
    """Construye el GridWorld y la lista de TeamAgent a partir de ScenarioConfig."""
    grid = GridWorld(
        width=config.width,
        height=config.height,
        default_terrain=config.default_terrain,
        default_moisture=config.default_moisture,
        moore_neighborhood=config.moore_neighborhood,
    )

    map_rng = random.Random(config.map_seed if config.map_seed is not None else config.fire_seed)

    if config.terrain_mix:
        terrains = [TerrainType(k) for k in config.terrain_mix.keys()]
        weights = list(config.terrain_mix.values())
        for cell in grid.iter_cells():
            chosen_terrain = map_rng.choices(terrains, weights=weights, k=1)[0]
            grid.set_terrain(cell.x, cell.y, chosen_terrain)

    for x, y in config.non_combustible_cells:
        grid.set_terrain(x, y, TerrainType.NON_COMBUSTIBLE)

    for x, y in config.critical_cells:
        grid.set_cell_value(x, y, config.critical_value)

    for x, y in config.initial_fires:
        grid.ignite(x, y)

    if config.random_initial_fires > 0:
        combustible_coords = [
            (c.x, c.y)
            for c in grid.iter_cells()
            if c.is_combustible and not c.is_burning
        ]
        n_fires = min(config.random_initial_fires, len(combustible_coords))
        for fx, fy in map_rng.sample(combustible_coords, n_fires):
            grid.ignite(fx, fy)

    agents = [
        TeamAgent(
            agent_id=idx,
            pos=pos,
            max_resources=config.max_resources,
            vision_radius=config.vision_radius,
        )
        for idx, pos in enumerate(config.agent_positions)
    ]
    return grid, agents
