"""Pruebas unitarias para TeamAgent y ReactiveArchitecture."""

import random

from src.agents import ActionType, AgentStatus, TeamAgent
from src.architectures import ReactiveArchitecture
from src.environment import CellState, GridWorld, TerrainType


def test_agent_perception_global_vs_local() -> None:
    grid = GridWorld(width=10, height=10, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(0, 0)
    grid.ignite(9, 9)

    global_agent = TeamAgent(agent_id=1, pos=(5, 5), vision_radius=None)
    local_agent = TeamAgent(agent_id=2, pos=(1, 1), vision_radius=2)

    assert global_agent.perceive(grid) == {(0, 0), (9, 9)}
    assert local_agent.perceive(grid) == {(0, 0)}


def test_reactive_agent_extinguishes_adjacent_fire() -> None:
    grid = GridWorld(width=5, height=5, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(2, 3)

    agent = TeamAgent(agent_id=1, pos=(2, 2), max_resources=1)
    arch = ReactiveArchitecture()
    rng = random.Random(0)

    agent.perceive(grid)
    action = arch.decide(agent, grid, rng)
    assert action.action_type == ActionType.EXTINGUISH
    assert action.target == (2, 3)

    assert agent.execute_action(action, grid) is True
    assert grid.get_cell(2, 3).state == CellState.INTACT
    assert agent.resources == 0
    assert agent.status == AgentStatus.DEPLETED


def test_reactive_agent_moves_towards_nearest_fire() -> None:
    grid = GridWorld(width=10, height=10, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(8, 8)
    grid.ignite(3, 1)

    agent = TeamAgent(agent_id=1, pos=(1, 1), max_resources=5)
    arch = ReactiveArchitecture()
    rng = random.Random(0)

    agent.perceive(grid)
    action = arch.decide(agent, grid, rng)
    assert action.action_type == ActionType.MOVE
    assert action.target == (2, 1)
    assert agent.target == (3, 1)


def test_depleted_agent_waits() -> None:
    grid = GridWorld(width=5, height=5, default_terrain=TerrainType.DENSE_FOREST)
    grid.ignite(2, 2)

    agent = TeamAgent(agent_id=1, pos=(2, 2), max_resources=0)
    arch = ReactiveArchitecture()
    action = arch.decide(agent, grid, random.Random(0))
    assert action.action_type == ActionType.WAIT
