"""Script de entrada para ejecutar y visualizar el MVP (Arquitectura Reactiva)."""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from src.architectures import CentralizedArchitecture, DistributedArchitecture, ReactiveArchitecture
from src.environment import FireModel
from src.simulation import ScenarioConfig, SimulationEngine, build_environment
from src.visualization import GridRenderer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ejecuta el simulador de incendios (SVRAI).")
    parser.add_argument(
        "--arch",
        choices=["reactive", "centralized", "distributed"],
        default="reactive",
        help="Arquitectura de decisión a utilizar.",
    )
    parser.add_argument(
        "--scenario",
        type=Path,
        default=Path("configs/mvp_scenario.json"),
        help="Ruta al archivo JSON de escenario.",
    )
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Ejecuta la simulación sin abrir ventana interactiva.",
    )
    parser.add_argument(
        "--save-plot",
        type=Path,
        default=None,
        help="Guarda el estado final de la simulación en una imagen PNG.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = ScenarioConfig.from_json(args.scenario)
    grid, agents = build_environment(config)

    fire_model = FireModel(
        grid=grid,
        rng=random.Random(config.fire_seed),
        wind_bias=config.wind_bias,
    )
    if args.arch == "centralized":
        architecture = CentralizedArchitecture()
    elif args.arch == "distributed":
        architecture = DistributedArchitecture()
    else:
        architecture = ReactiveArchitecture()
    engine = SimulationEngine(
        grid=grid,
        fire_model=fire_model,
        agents=agents,
        architecture=architecture,
        max_steps=config.max_steps,
        agent_rng=random.Random(config.agent_seed),
        fire_spread_interval=config.fire_spread_interval,
        scheduled_fires=config.scheduled_fires,
    )

    renderer = None if (args.no_gui and args.save_plot is None) else GridRenderer()
    callback = None
    if renderer is not None and not args.no_gui:
        callback = lambda step, g, ag: renderer.draw(step, g, ag, interactive=True)

    summary = engine.run(on_step=callback)

    print(f"\n=== Resumen de Simulación ({architecture.name}) ===")
    for key, value in summary.to_dict().items():
        print(f"  {key}: {value}")

    if renderer is not None:
        if args.no_gui:
            renderer.draw(summary.steps_run, grid, agents, interactive=False)
        if args.save_plot is not None:
            renderer.save_snapshot(args.save_plot)
            print(f"\nImagen guardada en: {args.save_plot}")
        renderer.close(keep_open=not args.no_gui)


if __name__ == "__main__":
    main()
