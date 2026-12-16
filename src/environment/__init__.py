"""Módulo de entorno: cuadrícula GridWorld y modelo de propagación del fuego."""

from .fire_model import FireModel
from .grid import Cell, CellState, GridWorld, TerrainProperties, TerrainType

__all__ = [
    "Cell",
    "CellState",
    "FireModel",
    "GridWorld",
    "TerrainProperties",
    "TerrainType",
]
