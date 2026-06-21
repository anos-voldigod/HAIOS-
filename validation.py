# validation.py
"""
Utility module to collect ground‑truth system metrics, train a lightweight ML model,
and evaluate the accuracy of HAIOS heuristic metrics (CPU, RAM, burnout risk).

The module works with the existing SQLite database (haios.db) used by `database.py`.
It creates a temporary table `validation_metrics` to store true system measurements
paired with telemetry IDs.
"""

from _plotly_utils.colors import plotlyjs
from _plotly_utils.colors import plotlyjs
import os
import time
import datetime
import sqlite3
import logging
from typing import Dict, List

# Optional heavy imports – guarded so the app works even if they are missing.
try:
    import psutil
except Exception:
    psutil = None

# Heavy imports – optional. If unavailable, the validation UI will warn the user.
try:
    import numpy as np
    from sklearn.linear_model import LinearRegression
    import pandas as pd
    import plotly.express as px
    import plotly.graph_objs as go
    from plotly.subplots import make_subplots
except Exception:
    np = None
    LinearRegression = None
    pd = None
    px = None
    go = None
    make_subplots = None

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def _get_db_path() -> str:
    """Return absolute path to the SQLite DB used by the app."""
    from config import DB_PATH
    if not os.path.isabs(DB_PATH):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "."))
        return os.path.join(root, DB_PATH)
    return DB_PATH

def _ensure_validation_table() -> None:
    """Create the temporary validation_metrics table if it does not exist."""
    db_path = _get_db_path()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS validation_metrics (
                ts TEXT PRIMARY KEY,
                telemetry_id INTEGER,
                true_cpu REAL,
                true_ram REAL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()

# ---------------------------------------------------------------------------
# Data collection
# ---------------------------------------------------------------------------

def collect_training_data(duration: int = 300) -> None:
    """Collect ground‑truth CPU / RAM data for *duration* seconds.
    """
    if psutil is None:
        logger.warning("psutil not available – cannot collect validation data.")
        return
    _ensure_validation_table()
    db_path = _get_db_path()
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    start = time.time()
    logger.info(f"Starting validation data collection for {duration}s")
    while time.time() - start < duration:
        ts = datetime.datetime.utcnow().isoformat()
        cur.execute("SELECT MAX(rowid) FROM telemetry_logs")
        telemetry_id = cur.fetchone()[0] or None
        true_cpu = psutil.cpu_percent(interval=0.1)
        true_ram = psutil.virtual_memory().percent
        cur.execute(
            "INSERT OR REPLACE INTO validation_metrics (ts, telemetry_id, true_cpu, true_ram) VALUES (?,?,?,?)",
            (ts, telemetry_id, true_cpu, true_ram),
        )
        conn.commit()
        time.sleep(1)
    conn.close()
    logger.info("Validation data collection completed")

# ---------------------------------------------------------------------------
# Model training & evaluation
# ---------------------------------------------------------------------------

def _load_features_and_targets() -> "pd.DataFrame":
    """Join telemetry logs with validation metrics and return a DataFrame.
    """
    if pd is None:
        raise RuntimeError("pandas is required for training")
    _ensure_validation_table()
    db_path = _get_db_path()
    conn = sqlite3.connect(db_path)
    query = """
        SELECT t.rowid AS telemetry_id, t.keystrokes, t.idle_time, t.pid,
               v.true_cpu, v.true_ram, v.ts
        FROM telemetry_logs t
        JOIN validation_metrics v ON t.rowid = v.telemetry_id
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    if psutil is not None:
        pid_cpu_vals = []
        for pid in df["pid"]:
            try:
                proc = psutil.Process(pid)
                pid_cpu_vals.append(proc.cpu_percent(interval=0.1))
            except Exception:
                pid_cpu_vals.append(0.0)
        df["pid_cpu"] = pid_cpu_vals
    else:
        df["pid_cpu"] = 0.0
    return df

def train_model() -> Dict[str, any]:
    """Train LinearRegression models for CPU and RAM and return them with coefficients."""
    if LinearRegression is None:
        raise RuntimeError("scikit‑learn is required for model training")
    df = _load_features_and_targets()
    X = df[["keystrokes", "idle_time", "pid_cpu"]].values
    y_cpu = df["true_cpu"].values
    y_ram = df["true_ram"].values
    cpu_model = LinearRegression().fit(X, y_cpu)
    ram_model = LinearRegression().fit(X, y_ram)
    return {
        "cpu_model": cpu_model,
        "ram_model": ram_model,
        "coefficients": {
            "cpu": dict(zip(["keystrokes", "idle_time", "pid_cpu"], cpu_model.coef_)),
            "ram": dict(zip(["keystrokes", "idle_time", "pid_cpu"], ram_model.coef_)),
        },
    }

def evaluate(models: Dict[str, any]) -> Dict[str, float]:
    """Compare heuristic metrics with true values and return error statistics."""
    from analytics import compute_snapshot
    snapshot = compute_snapshot()
    pred_cpu = snapshot["cpu_usage"]
    pred_ram = snapshot["ram_usage"]
    _ensure_validation_table()
    db_path = _get_db_path()
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT true_cpu, true_ram FROM validation_metrics ORDER BY ts DESC LIMIT 1")
    row = cur.fetchone()
    conn.close()
    if row is None:
        raise RuntimeError("No validation data – run collect_training_data first")
    true_cpu, true_ram = row
    rmse = lambda a, b: ((a - b) ** 2) ** 0.5
    mae = lambda a, b: abs(a - b)
    return {
        "cpu_rmse": rmse(pred_cpu, true_cpu),
        "cpu_mae": mae(pred_cpu, true_cpu),
        "ram_rmse": rmse(pred_ram, true_ram),
        "ram_mae": mae(pred_ram, true_ram),
        "true_cpu": true_cpu,
        "true_ram": true_ram,
        "pred_cpu": pred_cpu,
        "pred_ram": pred_ram,
    }

def run_full_pipeline(duration: int = 300) -> Dict[str, any]:
    """Collect data, train models, evaluate and return all stats."""
    collect_training_data(duration)
    models = train_model()
    stats = evaluate(models)
    stats["coefficients"] = models["coefficients"]
    return stats

# ---------------------------------------------------------------------------
# Plotting helpers for Streamlit UI
# ---------------------------------------------------------------------------

def plot_comparison() -> "plotly.graph_objs.Figure":
    """Return a Plotly figure comparing true vs. heuristic CPU/RAM over time.
    If Plotly is not installed, return a minimal placeholder figure with a warning.
    """
    if px is None or make_subplots is None:
        # Create a very simple placeholder figure using Plotly if possible, otherwise skip.
        if go is not None:
            fig = go.Figure()
            fig.add_annotation(text="Plotly not installed – metrics validation chart unavailable",
                               xref="paper", yref="paper",
                               x=0.5, y=0.5, showarrow=False,
                               font=dict(color="red", size=14))
            return fig
        else:
            raise RuntimeError("Plotly is required for visualization")
    df = _load_features_and_targets()
    # Simple heuristic proxies (same as before)
    df["heuristic_cpu"] = df["keystrokes"] * 0.1
    df["heuristic_ram"] = df["idle_time"].apply(lambda t: 20 if t < 60 else 50)
    # Plot true vs heuristic
    fig_cpu = px.line(df, x="ts", y=["true_cpu", "heuristic_cpu"], title="CPU: True vs Heuristic")
    fig_ram = px.line(df, x="ts", y=["true_ram", "heuristic_ram"], title="RAM: True vs Heuristic")
    # Combine into subplots
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, subplot_titles=("CPU", "RAM"))
    for trace in fig_cpu.data:
        fig.add_trace(trace, row=1, col=1)
    for trace in fig_ram.data:
        fig.add_trace(trace, row=2, col=1)
    fig.update_layout(height=600, showlegend=True)
    return fig

