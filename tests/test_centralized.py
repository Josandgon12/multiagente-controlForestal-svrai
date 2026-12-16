"""Pruebas unitarias y de integración para CentralizedArchitecture."""

import random

from src.agents import ActionType, TeamAgent
from src.architectures import CentralizedArchitecture, ReactiveArchitecture
from src.environment import FireModel, GridWorld, TerrainType
from src.simulation import ScenarioConfig, SimulationEngine, build_environment


def test_centralized_assigns_disjoint_targets() -> None:
    grid = GridWorld(width=10, height=10, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(1, 8)
    grid.ignite(8, 1)

    agents = [
        TeamAgent(agent_id=0, pos=(1, 1), max_resources=10),
        TeamAgent(agent_id=1, pos=(2, 1), max_resources=10),
    ]
    arch = CentralizedArchitecture()
    rng = random.Random(0)

    for a in agents:
        a.perceive(grid)
    arch.coordinate(agents, grid, step=1, rng=rng)

    targets = [a.target for a in agents]
    assert None not in targets
    assert len(set(targets)) == 2  # Sin asignaciones redundantes


def test_centralized_extinguishes_assigned_adjacent_target() -> None:
    grid = GridWorld(width=5, height=5, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(2, 3)

    agents = [TeamAgent(agent_id=0, pos=(2, 2), max_resources=5)]
    arch = CentralizedArchitecture()
    rng = random.Random(0)

    agents[0].perceive(grid)
    arch.coordinate(agents, grid, step=1, rng=rng)
    action = arch.decide(agents[0], grid, rng)

    assert action.action_type == ActionType.EXTINGUISH
    assert action.target == (2, 3)


def test_centralized_avoids_redundant_targeting_vs_reactive() -> None:
    # Escenario con 2 focos y 2 equipos cercanos entre sí pero con foco secundario cercano
    config = ScenarioConfig(
        width=16,
        height=16,
        default_moisture=0.35,
        initial_fires=[(3, 3), (12, 12)],
        agent_positions=[(4, 4), (5, 4)],
        max_resources=25,
        max_steps=60,
        fire_seed=42,
        agent_seed=100,
    )

    def run_with(arch):
        grid, agents = build_environment(config)
        engine = SimulationEngine(
            grid=grid,
            fire_model=FireModel(grid, rng=random.Random(config.fire_seed)),
            agents=agents,
            architecture=arch,
            max_steps=config.max_steps,
            agent_rng=random.Random(config.agent_seed),
        )
        return engine.run()

    res_reactive = run_with(ReactiveArchitecture())
    res_central = run_with(CentralizedArchitecture())

    assert res_central.architecture == "centralized"
    assert res_central.redundant_targeting_steps == 0
    assert res_central.redundant_targeting_steps <= res_reactive.redundant_targeting_steps
