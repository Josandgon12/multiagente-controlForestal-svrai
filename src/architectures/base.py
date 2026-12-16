"""Interfaz base para las arquitecturas de decisión intercambiables."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod

from src.agents import Action, TeamAgent
from src.environment import GridWorld


class DecisionArchitecture(ABC):
    """Define el contrato común para todas las arquitecturas (reactiva, centralizada, distribuida)."""

    name: str = "base"

    def coordinate(
        self,
        agents: list[TeamAgent],
        grid: GridWorld,
        step: int,
        rng: random.Random,
    ) -> None:
        """Fase opcional de comunicación y coordinación previa a la decisión individual."""

    @abstractmethod
    def decide(
        self,
        agent: TeamAgent,
        grid: GridWorld,
        rng: random.Random,
    ) -> Action:
        """Devuelve la acción física que ejecutará el agente en el paso actual."""
