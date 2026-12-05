"""SQLite manager for experiment configurations, simulation results, and fault logs."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "zonal_experiments.db"


class DBManager:
    """Thread-safe lightweight SQLite wrapper for dashboard persistence."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or DEFAULT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    n_zones INTEGER NOT NULL,
                    n_services INTEGER NOT NULL,
                    fault_id TEXT NOT NULL,
                    fault_target TEXT NOT NULL,
                    fault_severity TEXT NOT NULL,
                    duration_s REAL NOT NULL,
                    repetitions INTEGER NOT NULL,
                    seed_start INTEGER NOT NULL,
                    strategies_json TEXT NOT NULL,
                    config_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS experiment_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    experiment_id INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
                    strategy TEXT NOT NULL,
                    seed INTEGER NOT NULL,
                    fault TEXT NOT NULL,
                    fault_zone TEXT,
                    fault_service TEXT,
                    recovery_time_s REAL,
                    downtime_s REAL,
                    continuity_pct REAL,
                    recovery_rate_pct REAL,
                    dmr_p0p1_pct REAL,
                    dmr_all_pct REAL,
                    cpu_mean_pct REAL,
                    mem_mean_pct REAL,
                    cpu_overhead_pct REAL,
                    mem_overhead_pct REAL,
                    net_overhead_mbps REAL,
                    migrations INTEGER,
                    degraded_count INTEGER,
                    shed_count INTEGER,
                    failed_recoveries INTEGER,
                    p0_interruption_s REAL,
                    p1_interruption_s REAL,
                    detection_s REAL,
                    raw_metrics_json TEXT
                );

                CREATE TABLE IF NOT EXISTS fault_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    sim_time_s REAL NOT NULL,
                    target TEXT NOT NULL,
                    fault_category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    duration_s REAL,
                    intensity_json TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    notes TEXT
                );

                CREATE TABLE IF NOT EXISTS alert_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT UNIQUE NOT NULL,
                    created_at TEXT NOT NULL,
                    sim_time_s REAL NOT NULL,
                    dtc_code TEXT NOT NULL,
                    fault_code TEXT NOT NULL,
                    fault_category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    affected_zone TEXT NOT NULL,
                    fault_description TEXT NOT NULL,
                    sound_pattern TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    acknowledged_at TEXT,
                    resolution_status TEXT NOT NULL DEFAULT 'Active',
                    recovery_status TEXT NOT NULL DEFAULT 'Monitoring',
                    is_active INTEGER NOT NULL DEFAULT 1
                );
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # ---- Fault Injection Logs ---------------------------------------------------------
    def log_fault_event(
        self,
        sim_time_s: float,
        target: str,
        fault_category: str,
        severity: str,
        duration_s: float | None,
        intensity: dict[str, Any],
        strategy: str,
        notes: str = "",
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO fault_events
                (created_at, sim_time_s, target, fault_category, severity, duration_s, intensity_json, strategy, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self._now_iso(),
                    float(sim_time_s),
                    target,
                    fault_category,
                    severity,
                    None if duration_s is None else float(duration_s),
                    json.dumps(intensity),
                    strategy,
                    notes,
                ),
            )
            return int(cur.lastrowid)

    def get_fault_events(self, limit: int = 100) -> pd.DataFrame:
        with self._connect() as conn:
            df = pd.read_sql_query(
                "SELECT * FROM fault_events ORDER BY id DESC LIMIT ?",
                conn,
                params=(int(limit),),
            )
        return df

    def clear_fault_events(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM fault_events")

    # ---- Experiment Configurations & Results -----------------------------------------
    def save_experiment_config(self, cfg: dict[str, Any]) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO experiments
                (name, created_at, n_zones, n_services, fault_id, fault_target,
                 fault_severity, duration_s, repetitions, seed_start, strategies_json, config_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cfg["name"],
                    self._now_iso(),
                    int(cfg["n_zones"]),
                    int(cfg["n_services"]),
                    cfg["fault_id"],
                    cfg["fault_target"],
                    cfg["fault_severity"],
                    float(cfg["duration_s"]),
                    int(cfg["repetitions"]),
                    int(cfg["seed_start"]),
                    json.dumps(cfg["strategies"]),
                    json.dumps(cfg),
                ),
            )
            return int(cur.lastrowid)

    def save_experiment_runs(self, experiment_id: int, runs: list[dict[str, Any]]) -> None:
        with self._connect() as conn:
            for r in runs:
                conn.execute(
                    """
                    INSERT INTO experiment_runs
                    (experiment_id, strategy, seed, fault, fault_zone, fault_service,
                     recovery_time_s, downtime_s, continuity_pct, recovery_rate_pct,
                     dmr_p0p1_pct, dmr_all_pct, cpu_mean_pct, mem_mean_pct,
                     cpu_overhead_pct, mem_overhead_pct, net_overhead_mbps,
                     migrations, degraded_count, shed_count, failed_recoveries,
                     p0_interruption_s, p1_interruption_s, detection_s, raw_metrics_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(experiment_id),
                        r["strategy"],
                        int(r["seed"]),
                        r["fault"],
                        r.get("fault_zone", ""),
                        r.get("fault_service", ""),
                        r.get("recovery_time_s"),
                        r.get("downtime_s"),
                        r.get("continuity_pct"),
                        r.get("recovery_rate_pct"),
                        r.get("dmr_p0p1_pct"),
                        r.get("dmr_all_pct"),
                        r.get("cpu_mean_pct"),
                        r.get("mem_mean_pct"),
                        r.get("cpu_overhead_pct"),
                        r.get("mem_overhead_pct"),
                        r.get("net_overhead_mbps"),
                        int(r.get("migrations", 0)),
                        int(r.get("degraded_count", 0)),
                        int(r.get("shed_count", 0)),
                        int(r.get("failed_recoveries", 0)),
                        r.get("p0_interruption_s"),
                        r.get("p1_interruption_s"),
                        r.get("detection_s"),
                        json.dumps(r.get("raw", {})),
                    ),
                )

    def list_experiments(self) -> pd.DataFrame:
        with self._connect() as conn:
            return pd.read_sql_query(
                """
                SELECT e.*, COUNT(r.id) AS completed_runs
                FROM experiments e
                LEFT JOIN experiment_runs r ON r.experiment_id = e.id
                GROUP BY e.id
                ORDER BY e.id DESC
                """,
                conn,
            )

    def get_experiment_runs(self, experiment_id: int) -> pd.DataFrame:
        with self._connect() as conn:
            return pd.read_sql_query(
                "SELECT * FROM experiment_runs WHERE experiment_id = ? ORDER BY strategy, seed",
                conn,
                params=(int(experiment_id),),
            )

    def delete_experiment(self, experiment_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM experiments WHERE id = ?", (int(experiment_id),))

    # ---- Cockpit Alert Events --------------------------------------------------------
    def insert_alert_event(self, alert: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO alert_events
                (event_id, created_at, sim_time_s, dtc_code, fault_code, fault_category,
                 severity, affected_zone, fault_description, sound_pattern,
                 acknowledged, acknowledged_at, resolution_status, recovery_status, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert["event_id"],
                    alert.get("created_at") or self._now_iso(),
                    float(alert.get("sim_time_s", 0.0)),
                    alert["dtc_code"],
                    alert["fault_code"],
                    alert["fault_category"],
                    alert["severity"],
                    alert["affected_zone"],
                    alert["fault_description"],
                    alert["sound_pattern"],
                    int(bool(alert.get("acknowledged", False))),
                    alert.get("acknowledged_at"),
                    alert.get("resolution_status", "Active"),
                    alert.get("recovery_status", "Monitoring"),
                    int(bool(alert.get("is_active", True))),
                ),
            )

    def acknowledge_alert(self, event_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE alert_events SET acknowledged = 1, acknowledged_at = ? WHERE event_id = ?",
                (self._now_iso(), event_id),
            )

    def update_alert_resolution(
        self,
        event_id: str,
        resolution_status: str,
        recovery_status: str,
        is_active: bool,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE alert_events
                SET resolution_status = ?, recovery_status = ?, is_active = ?
                WHERE event_id = ?
                """,
                (resolution_status, recovery_status, int(bool(is_active)), event_id),
            )

    def get_alert_events(self, limit: int = 100) -> pd.DataFrame:
        with self._connect() as conn:
            return pd.read_sql_query(
                "SELECT * FROM alert_events ORDER BY id DESC LIMIT ?",
                conn,
                params=(int(limit),),
            )

    def clear_alert_events(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM alert_events")
