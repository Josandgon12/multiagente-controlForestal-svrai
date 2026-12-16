"""Pruebas unitarias y de integración para DistributedArchitecture."""

import random

from src.agents import TeamAgent
from src.architectures import DistributedArchitecture
from src.environment import FireModel, GridWorld, TerrainType
from src.simulation import ScenarioConfig, SimulationEngine, build_environment


def test_distributed_shares_local_observations() -> None:
    grid = GridWorld(width=12, height=12, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(1, 1)  # Solo lo ve el agente 0

    agents = [
        TeamAgent(agent_id=0, pos=(2, 2), vision_radius=2, max_resources=10),
        TeamAgent(agent_id=1, pos=(10, 10), vision_radius=2, max_resources=10),
    ]
    arch = DistributedArchitecture(comm_radius=None)
    rng = random.Random(0)

    for a in agents:
        a.perceive(grid)
    assert (1, 1) not in agents[1].known_fires

    arch.coordinate(agents, grid, step=1, rng=rng)
    assert (1, 1) in agents[1].known_fires
    assert arch.messages_sent > 0


def test_distributed_resolves_claim_conflicts_without_duplication() -> None:
    grid = GridWorld(width=10, height=10, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(3, 3)
    grid.ignite(8, 8)

    # Ambos están más cerca de (3, 3) que de (8, 8), pero el agente 0 está más cerca de (3, 3)
    agents = [
        TeamAgent(agent_id=0, pos=(3, 4), max_resources=10),
        TeamAgent(agent_id=1, pos=(3, 5), max_resources=10),
    ]
    arch = DistributedArchitecture()
    rng = random.Random(0)

    for a in agents:
        a.perceive(grid)
    arch.coordinate(agents, grid, step=1, rng=rng)

    assert agents[0].target == (3, 3)
    assert agents[1].target == (8, 8)


def test_distributed_simulation_reproducible_and_zero_redundancy() -> None:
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

    def run_once():
        grid, agents = build_environment(config)
        engine = SimulationEngine(
            grid=grid,
            fire_model=FireModel(grid, rng=random.Random(config.fire_seed)),
            agents=agents,
            architecture=DistributedArchitecture(),
            max_steps=config.max_steps,
            agent_rng=random.Random(config.agent_seed),
        )
        return engine.run()

    res_a = run_once()
    res_b = run_once()
    assert res_a == res_b
    assert res_a.architecture == "distributed"
    assert res_a.redundant_targeting_steps == 0


def test_distributed_does_not_reinfect_cleared_fires() -> None:
    grid = GridWorld(width=10, height=10, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(1, 1)

    agents = [
        TeamAgent(agent_id=0, pos=(1, 1), vision_radius=2, max_resources=10),
        TeamAgent(agent_id=1, pos=(8, 8), vision_radius=2, max_resources=10),
    ]
    arch = DistributedArchitecture()
    rng = random.Random(0)

    # Paso 1: agente 0 ve (1, 1) y lo comparte con agente 1
    for a in agents:
        a.perceive(grid)
    arch.coordinate(agents, grid, step=1, rng=rng)
    assert (1, 1) in agents[1].known_fires

    # Agente 0 apaga (1, 1); agente 1 sigue lejos sin verlo
    grid.extinguish(1, 1)
    for a in agents:
        a.perceive(grid)
    # Aunque agente 1 aún tenía (1, 1), agente 0 ya lo confirmó apagado
    arch.coordinate(agents, grid, step=2, rng=rng)
    assert (1, 1) not in agents[0].known_fires
    assert (1, 1) not in agents[1].known_fires
