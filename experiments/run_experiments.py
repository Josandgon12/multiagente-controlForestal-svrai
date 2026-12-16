"""Corredor automatizado de experimentos multi-semilla y multi-escenario (Fase 4)."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from dataclasses import replace
from typing import Callable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.architectures import (
    CentralizedArchitecture,
    DecisionArchitecture,
    DistributedArchitecture,
    ReactiveArchitecture,
)
from src.environment import FireModel, TerrainType
from src.simulation import ScenarioConfig, SimulationEngine, build_environment

ArchitectureFactory = Callable[[], DecisionArchitecture]

ARCHITECTURES: dict[str, ArchitectureFactory] = {
    "reactive": ReactiveArchitecture,
    "centralized": CentralizedArchitecture,
    "distributed": lambda: DistributedArchitecture(comm_radius=None),
    "distributed_local_comm": lambda: DistributedArchitecture(comm_radius=8),
}


def load_experiment_scenarios(path: str | Path) -> list[tuple[str, ScenarioConfig]]:
    """Carga una lista de escenarios nombrados desde un archivo JSON."""
    raw_list = json.loads(Path(path).read_text(encoding="utf-8"))
    scenarios: list[tuple[str, ScenarioConfig]] = []
    for item in raw_list:
        name = item["name"]
        raw_sched = item.get("scheduled_fires", {})
        scheduled = {int(k): [tuple(p) for p in v] for k, v in raw_sched.items()}
        cfg = ScenarioConfig(
            width=item.get("width", 20),
            height=item.get("height", 20),
            default_terrain=TerrainType(item.get("default_terrain", "dense_forest")),
            default_moisture=item.get("default_moisture", 0.2),
            moore_neighborhood=item.get("moore_neighborhood", True),
            wind_bias=tuple(item.get("wind_bias", [0.0, 0.0])),  # type: ignore[arg-type]
            initial_fires=[tuple(p) for p in item.get("initial_fires", [[10, 10]])],
            agent_positions=[tuple(p) for p in item.get("agent_positions", [[2, 2]])],
            max_resources=item.get("max_resources", 25),
            vision_radius=item.get("vision_radius", None),
            max_steps=item.get("max_steps", 120),
            fire_spread_interval=item.get("fire_spread_interval", 1),
            terrain_mix=item.get("terrain_mix", {}),
            random_initial_fires=item.get("random_initial_fires", 0),
            non_combustible_cells=[tuple(p) for p in item.get("non_combustible_cells", [])],
            critical_cells=[tuple(p) for p in item.get("critical_cells", [])],
            critical_value=item.get("critical_value", 5.0),
            scheduled_fires=scheduled,
        )
        scenarios.append((name, cfg))
    return scenarios


def run_benchmark(
    scenarios: list[tuple[str, ScenarioConfig]],
    n_seeds: int = 20,
    base_seed: int = 1000,
    arch_names: list[str] | None = None,
) -> pd.DataFrame:
    """Ejecuta todas las arquitecturas sobre cada escenario y semilla pareada."""
    selected_archs = arch_names if arch_names is not None else list(ARCHITECTURES.keys())
    rows: list[dict[str, object]] = []

    for scenario_name, base_cfg in scenarios:
        for seed_idx in range(n_seeds):
            fire_seed = base_seed + seed_idx
            agent_seed = base_seed * 10 + seed_idx
            map_seed = base_seed * 100 + seed_idx
            iter_cfg = replace(base_cfg, fire_seed=fire_seed, agent_seed=agent_seed, map_seed=map_seed)

            for arch_key in selected_archs:
                factory = ARCHITECTURES[arch_key]
                arch = factory()

                grid, agents = build_environment(iter_cfg)
                fire_model = FireModel(
                    grid=grid,
                    rng=random.Random(fire_seed),
                    wind_bias=iter_cfg.wind_bias,
                )
                engine = SimulationEngine(
                    grid=grid,
                    fire_model=fire_model,
                    agents=agents,
                    architecture=arch,
                    max_steps=iter_cfg.max_steps,
                    agent_rng=random.Random(agent_seed),
                    fire_spread_interval=iter_cfg.fire_spread_interval,
                    scheduled_fires=iter_cfg.scheduled_fires,
                )
                summary = engine.run()
                row = summary.to_dict()
                row["architecture"] = arch_key
                row["scenario"] = scenario_name
                row["seed"] = fire_seed
                row["messages_sent"] = getattr(arch, "messages_sent", 0)
                row["burning_curve"] = [m.burning_cells for m in engine.collector.history]
                rows.append(row)

    return pd.DataFrame(rows)


def summarize_results(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa resultados por escenario y arquitectura calculando media y desviación estándar."""
    metrics_cols = [
        "affected_pct",
        "weighted_damage_pct",
        "steps_run",
        "fires_extinguished",
        "total_moves",
        "redundant_targeting_steps",
        "assignment_efficiency",
        "messages_sent",
    ]
    agg = df.groupby(["scenario", "architecture"], sort=False)[metrics_cols].agg(["mean", "std"])
    agg.columns = [f"{col}_{stat}" for col, stat in agg.columns]
    containment_rate = (
        df.groupby(["scenario", "architecture"], sort=False)["contained"]
        .mean()
        .mul(100.0)
        .rename("containment_rate_pct")
    )
    summary = agg.join(containment_rate).reset_index()
    return summary.round(3)


def _plot_grouped_bars(
    df: pd.DataFrame,
    metric: str,
    ylabel: str,
    title: str,
    out_path: Path,
) -> None:
    """Genera un gráfico de barras agrupadas (media ± std) por escenario y arquitectura."""
    scenarios = list(dict.fromkeys(df["scenario"]))
    archs = list(dict.fromkeys(df["architecture"]))

    means = df.groupby(["scenario", "architecture"])[metric].mean().unstack("architecture").reindex(index=scenarios, columns=archs)
    stds = df.groupby(["scenario", "architecture"])[metric].std().fillna(0.0).unstack("architecture").reindex(index=scenarios, columns=archs)

    x = np.arange(len(scenarios))
    width = 0.8 / max(1, len(archs))

    fig, ax = plt.subplots(figsize=(10, 5))
    for i, arch in enumerate(archs):
        offset = (i - (len(archs) - 1) / 2.0) * width
        ax.bar(
            x + offset,
            means[arch].values,
            width=width,
            yerr=stds[arch].values,
            capsize=3,
            label=arch,
            alpha=0.9,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, rotation=15, ha="right")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(title="Arquitectura")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def generate_plots(df: pd.DataFrame, plots_dir: Path) -> list[Path]:
    """Genera las gráficas comparativas principales a partir del DataFrame de resultados."""
    plots_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    specs = [
        (
            "affected_pct",
            "Superficie afectada (%)",
            "Superficie afectada por escenario y arquitectura (media ± std)",
            plots_dir / "affected_pct_comparison.png",
        ),
        (
            "weighted_damage_pct",
            "Daño ponderado (%)",
            "Daño ponderado por prioridad de zona (media ± std)",
            plots_dir / "weighted_damage_comparison.png",
        ),
        (
            "steps_run",
            "Pasos hasta fin / contención",
            "Duración de la emergencia por escenario y arquitectura (media ± std)",
            plots_dir / "containment_time_comparison.png",
        ),
        (
            "redundant_targeting_steps",
            "Pasos-agente redundantes",
            "Duplicidades de objetivo por escenario y arquitectura (media ± std)",
            plots_dir / "redundancy_comparison.png",
        ),
        (
            "assignment_efficiency",
            "Eficiencia de asignación",
            "Eficiencia (extinciones / acciones) por escenario y arquitectura (media ± std)",
            plots_dir / "efficiency_comparison.png",
        ),
    ]

    for metric, ylabel, title, out_path in specs:
        _plot_grouped_bars(df, metric, ylabel, title, out_path)
        generated.append(out_path)

    if "burning_curve" in df.columns:
        temporal_path = plots_dir / "temporal_burning_curve.png"
        _plot_temporal_curves(df, temporal_path)
        generated.append(temporal_path)

    return generated


def _plot_temporal_curves(df: pd.DataFrame, out_path: Path) -> None:
    """Genera un panel con la evolución media de celdas ardiendo paso a paso."""
    scenarios = list(dict.fromkeys(df["scenario"]))
    archs = list(dict.fromkeys(df["architecture"]))
    n = len(scenarios)
    cols = 2
    rows_n = max(1, (n + 1) // 2)

    fig, axes = plt.subplots(rows_n, cols, figsize=(12, 4 * rows_n), squeeze=False)
    for idx, scenario in enumerate(scenarios):
        ax = axes[idx // cols][idx % cols]
        sub_s = df[df["scenario"] == scenario]
        for arch in archs:
            curves = sub_s[sub_s["architecture"] == arch]["burning_curve"].tolist()
            if not curves:
                continue
            max_len = max(len(c) for c in curves)
            if max_len == 0:
                continue
            padded = np.array([c + [0] * (max_len - len(c)) for c in curves], dtype=float)
            mean_curve = padded.mean(axis=0)
            ax.plot(np.arange(1, max_len + 1), mean_curve, label=arch, linewidth=1.8)

        ax.set_title(scenario)
        ax.set_xlabel("Paso de simulación")
        ax.set_ylabel("Celdas ardiendo (media)")
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend(fontsize=8)

    # Ocultar ejes sobrantes si n es impar
    for idx in range(n, rows_n * cols):
        axes[idx // cols][idx % cols].set_visible(False)

    fig.suptitle("Evolución temporal del incendio por escenario y arquitectura", fontsize=13)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ejecuta experimentos comparativos SVRAI.")
    parser.add_argument(
        "--scenarios",
        type=Path,
        default=Path("configs/experiments.json"),
        help="Ruta al JSON con los escenarios de experimento.",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        default=20,
        help="Número de réplicas (semillas) por escenario y arquitectura.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("results"),
        help="Directorio de salida para CSVs y gráficas.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    scenarios = load_experiment_scenarios(args.scenarios)
    df = run_benchmark(scenarios, n_seeds=args.seeds)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = args.out_dir / "raw_results.csv"
    summary_csv = args.out_dir / "summary_by_scenario.csv"

    df.drop(columns=["burning_curve"], errors="ignore").to_csv(raw_csv, index=False)
    summary_df = summarize_results(df)
    summary_df.to_csv(summary_csv, index=False)

    plots = generate_plots(df, args.out_dir / "plots")

    print(f"Experimentos completados: {len(df)} ejecuciones totales.")
    print(f"Resultados detallados: {raw_csv}")
    print(f"Resumen agregado: {summary_csv}")
    print(f"Gráficas generadas: {len(plots)} en {args.out_dir / 'plots'}\n")
    print(summary_df.to_string(index=False))


if __name__ == "__main__":
    main()
