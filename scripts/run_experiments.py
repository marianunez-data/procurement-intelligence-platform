"""Run every backtest of the project and cache the results (about 30 minutes on 2 CPUs).

    python scripts/run_experiments.py            # everything
    python scripts/run_experiments.py inflow     # one arena
"""
from __future__ import annotations

import sys
import time
import warnings

warnings.filterwarnings("ignore")

from p2p.data import company_series, panel  # noqa: E402
from p2p.forecasting import backtest as bt  # noqa: E402
from p2p.forecasting import models_dl, models_ml, models_stats, montecarlo  # noqa: E402
from p2p.forecasting.registry import run_or_load  # noqa: E402
from p2p.forecasting.models_stats import statsforecast_model  # noqa: E402
from statsforecast.models import AutoETS, AutoTheta, Naive, SeasonalNaive, WindowAverage, AutoARIMA  # noqa: E402
from statsforecast.utils import ConformalIntervals  # noqa: E402


def inflow_models() -> dict:
    return {
        **models_stats.baseline_models(),
        **models_stats.statistical_models(),
        "Prophet": models_stats.prophet_model(),
        **models_ml.ml_models(),
        "N-HiTS": models_dl.neural_model("N-HiTS"),
        "N-BEATS": models_dl.neural_model("N-BEATS"),
        "Chronos-Bolt (zero-shot)": models_dl.chronos_model(),
        "Monte Carlo (structural demand)": montecarlo.demand_mc_model(),
    }


def company_models(target: str) -> dict:
    ci = ConformalIntervals(h=12, n_windows=4)
    mc_target = {"open_lines": "open_lines", "cash_out_usd": "cash_out"}[target]
    return {
        "Naive": statsforecast_model(Naive(alias="Naive"), "Naive"),
        "Seasonal Naive": statsforecast_model(SeasonalNaive(season_length=52, alias="Seasonal Naive"), "Seasonal Naive"),
        "Moving Average (13w)": statsforecast_model(WindowAverage(window_size=13, alias="Moving Average (13w)", prediction_intervals=ci), "Moving Average (13w)"),
        "ETS": statsforecast_model(AutoETS(season_length=1, alias="ETS"), "ETS"),
        "Theta": statsforecast_model(AutoTheta(season_length=52, alias="Theta"), "Theta"),
        "ARIMA": statsforecast_model(AutoARIMA(season_length=1, alias="ARIMA"), "ARIMA"),
        "Chronos-Bolt (zero-shot)": models_dl.chronos_model(),
        "Monte Carlo (process)": montecarlo.process_mc_model(mc_target, n_sims=500, name="Monte Carlo (process)"),
    }


def run(arena: str):
    if arena == "inflow":
        df, models = panel("pr_lines"), inflow_models()
    else:
        df, models = company_series(arena), company_models(arena)
    for split, origins in [("validation", bt.validation_cutoffs()), ("test", bt.test_cutoffs())]:
        for name, fn in models.items():
            t = time.time()
            run_or_load(name, fn, df, origins, arena, split)
            print(f"[{arena}/{split}] {name}: {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    arenas = sys.argv[1:] or ["inflow", "open_lines", "cash_out_usd"]
    for a in arenas:
        run(a)
