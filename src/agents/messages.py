"""Mensajes estructurados para la comunicación entre agentes en coordinación distribuida."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ObservationMsg:
    """Mensaje de difusión de focos observados y celdas confirmadas como apagadas."""

    sender_id: int
    sender_pos: tuple[int, int]
    known_fires: frozenset[tuple[int, int]]
    cleared_fires: frozenset[tuple[int, int]]


@dataclass(frozen=True)
class ClaimMsg:
    """Mensaje de reclamación/puja por un foco objetivo con coste estimado."""

    sender_id: int
    target: tuple[int, int]
    cost: float
