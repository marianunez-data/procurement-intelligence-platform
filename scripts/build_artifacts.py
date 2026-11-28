"""Build everything the dashboard and the agent read: forecasts from the extraction date, open-line ETAs,
SHAP drivers, copies of the arena results and a compact DuckDB file (data/app/).

    python scripts/build_artifacts.py
"""
import time
import warnings

warnings.filterwarnings("ignore")

from p2p.production import build_all  # noqa: E402

if __name__ == "__main__":
    t = time.time()
    build_all()
    print(f"Artifacts built in {time.time() - t:.0f}s")
