"""Pruebas para el corredor automatizado de experimentos (Fase 4)."""

from pathlib import Path

from experiments.run_experiments import (
    generate_plots,
    load_experiment_scenarios,
    run_benchmark,
    summarize_results,
)


def test_experiment_pipeline_runs_and_exports(tmp_path: Path) -> None:
    scenarios = load_experiment_scenarios("configs/experiments.json")[:2]
    df = run_benchmark(
        scenarios,
        n_seeds=2,
        arch_names=["reactive", "centralized", "distributed"],
    )

    assert len(df) == 2 * 2 * 3
    assert {"scenario", "architecture", "seed", "affected_pct", "redundant_targeting_steps"}.issubset(
        df.columns
    )

    summary = summarize_results(df)
    assert len(summary) == 2 * 3

    plots = generate_plots(df, tmp_path / "plots")
    assert len(plots) == 6
    for p in plots:
        assert p.exists()
