"""Pruebas unitarias para GridWorld y FireModel."""

import random

from src.environment import CellState, FireModel, GridWorld, TerrainType


def test_grid_dimensions_and_neighbors() -> None:
    grid = GridWorld(width=5, height=4, moore_neighborhood=True)
    assert len(grid.neighbors(0, 0)) == 3  # Esquina superior izquierda
    assert len(grid.neighbors(2, 2)) == 8  # Centro
    assert len(grid.neighbors(0, 2)) == 5  # Borde izquierdo


def test_non_combustible_never_ignites() -> None:
    grid = GridWorld(width=3, height=3, default_terrain=TerrainType.GRASSLAND, default_moisture=0.0)
    grid.set_terrain(1, 0, TerrainType.NON_COMBUSTIBLE)
    grid.set_terrain(0, 1, TerrainType.NON_COMBUSTIBLE)
    grid.set_terrain(1, 1, TerrainType.NON_COMBUSTIBLE)

    assert grid.ignite(0, 0) is True
    model = FireModel(grid, rng=random.Random(42))
    for _ in range(5):
        model.step()

    assert grid.get_cell(1, 0).state == CellState.INTACT
    assert grid.get_cell(0, 1).state == CellState.INTACT
    assert grid.get_cell(1, 1).state == CellState.INTACT


def test_fire_burns_out_after_fuel_consumed() -> None:
    grid = GridWorld(width=3, height=3, default_terrain=TerrainType.GRASSLAND, default_moisture=1.0)
    # Con moisture=1.0 no se propaga a vecinos, solo se consume el foco inicial
    grid.get_cell(1, 1).moisture = 0.0
    grid.ignite(1, 1)
    initial_fuel = grid.get_cell(1, 1).fuel

    model = FireModel(grid, rng=random.Random(7))
    for _ in range(initial_fuel):
        model.step()

    assert grid.get_cell(1, 1).state == CellState.BURNED
    assert grid.get_cell(1, 1).fuel == 0


def test_fire_propagation_is_deterministic_with_seed() -> None:
    def run_once(seed: int) -> dict[CellState, int]:
        g = GridWorld(width=10, height=10, default_terrain=TerrainType.DENSE_FOREST, default_moisture=0.1)
        g.ignite(5, 5)
        fm = FireModel(g, rng=random.Random(seed))
        for _ in range(6):
            fm.step()
        return g.count_by_state()

    assert run_once(123) == run_once(123)


def test_extinguish_sets_intact_and_cooldown() -> None:
    grid = GridWorld(width=3, height=3, default_terrain=TerrainType.DENSE_FOREST, default_moisture=0.0)
    grid.ignite(1, 1)
    assert grid.extinguish(1, 1, cooldown_steps=2) is True
    cell = grid.get_cell(1, 1)
    assert cell.state == CellState.INTACT
    assert cell.cooldown == 2
    assert grid.ignite(1, 1) is False  # Protegida durante cooldown
