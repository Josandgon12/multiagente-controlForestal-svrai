"""Pruebas de integración para SimulationEngine y MetricsCollector (MVP)."""

import random

from src.architectures import ReactiveArchitecture
from src.environment import FireModel
from src.simulation import ScenarioConfig, SimulationEngine, build_environment


def _run_scenario(fire_seed: int, agent_seed: int):
    config = ScenarioConfig(
        width=12,
        height=12,
        default_moisture=0.3,
        initial_fires=[(6, 6)],
        agent_positions=[(2, 2), (9, 9)],
        max_resources=20,
        max_steps=60,
        fire_seed=fire_seed,
        agent_seed=agent_seed,
    )
    grid, agents = build_environment(config)
    engine = SimulationEngine(
        grid=grid,
        fire_model=FireModel(grid, rng=random.Random(config.fire_seed)),
        agents=agents,
        architecture=ReactiveArchitecture(),
        max_steps=config.max_steps,
        agent_rng=random.Random(config.agent_seed),
    )
    return engine.run(), engine.collector.history


def test_simulation_is_reproducible_with_seeds() -> None:
    summary_a, history_a = _run_scenario(fire_seed=42, agent_seed=100)
    summary_b, history_b = _run_scenario(fire_seed=42, agent_seed=100)

    assert summary_a == summary_b
    assert history_a == history_b


def test_reactive_mvp_contains_small_fire_and_records_metrics() -> None:
    summary, history = _run_scenario(fire_seed=42, agent_seed=100)

    assert summary.architecture == "reactive"
    assert summary.steps_run > 0
    assert len(history) == summary.steps_run
    assert summary.contained is True
    assert summary.fires_extinguished > 0
    assert summary.time_to_first_intervention is not None
    assert 0.0 <= summary.affected_pct <= 100.0


def test_fire_spread_interval_and_procedural_map_seed() -> None:
    cfg = ScenarioConfig(
        width=10,
        height=10,
        initial_fires=[],
        random_initial_fires=3,
        terrain_mix={"dense_forest": 0.5, "shrubland": 0.3, "non_combustible": 0.2},
        agent_positions=[(0, 0)],
        max_resources=10,
        max_steps=10,
        fire_spread_interval=3,
        fire_seed=11,
        agent_seed=22,
        map_seed=99,
    )
    grid_a, _ = build_environment(cfg)
    grid_b, _ = build_environment(cfg)

    # Mismo map_seed -> exactamente el mismo mapa y focos iniciales
    assert [(c.x, c.y, c.terrain, c.state) for c in grid_a.iter_cells()] == [
        (c.x, c.y, c.terrain, c.state) for c in grid_b.iter_cells()
    ]
    assert len(grid_a.burning_cells()) == 3


def test_scheduled_fires_and_weighted_damage() -> None:
    cfg = ScenarioConfig(
        width=8,
        height=8,
        initial_fires=[(1, 1)],
        agent_positions=[(0, 0)],
        max_resources=20,
        max_steps=15,
        fire_spread_interval=3,
        critical_cells=[(6, 6)],
        critical_value=10.0,
        scheduled_fires={10: [(6, 6)]},
    )
    grid, agents = build_environment(cfg)
    assert grid.get_cell(6, 6).value == 10.0
    engine = SimulationEngine(
        grid=grid,
        fire_model=FireModel(grid, rng=random.Random(1)),
        agents=agents,
        architecture=ReactiveArchitecture(),
        max_steps=cfg.max_steps,
        agent_rng=random.Random(2),
        fire_spread_interval=cfg.fire_spread_interval,
        scheduled_fires=cfg.scheduled_fires,
    )
    summary = engine.run()
    # Aunque el primer foco se apague antes del paso 10, debe esperar a la oleada del paso 10
    assert summary.steps_run >= 10
