"""Experiment execution service connecting Page 6/7 to ``zonal.sim.Sim`` and SQLite."""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable

import numpy as np

from zonal import config as zconfig
from zonal import params as zparams
from zonal.sim import Sim


STRATEGY_LABELS = {
    "none": "No Recovery",
    "conventional": "Conventional Recovery",
    "proposed": "Proposed Recovery",
    "proposed_pred": "Proposed + Predictive",
}

SEVERITY_SCALES = {
    "Low": 0.65,
    "Medium": 1.0,
    "High": 1.25,
    "Critical": 1.5,
}


def build_fault_spec(
    fault_id: str,
    fault_target: str = "Random (Paired Seed)",
    severity: str = "Medium",
) -> dict[str, Any]:
    """Construct a ``Sim``-compatible fault specification from config/faults.yaml + overrides."""
    faults = zparams.load_faults()
    spec = deepcopy(faults[fault_id])
    scale = SEVERITY_SCALES.get(severity, 1.0)

    # Apply severity scaling to quantitative intensity parameters when present
    fp = dict(spec.get("params") or {})
    if "extra_cpu_pct" in fp:
        fp["extra_cpu_pct"] = round(min(95.0, fp["extra_cpu_pct"] * scale), 1)
    if "extra_mem_pct" in fp:
        fp["extra_mem_pct"] = round(min(95.0, fp["extra_mem_pct"] * scale), 1)
    if "delay_ms" in fp:
        fp["delay_ms"] = round(fp["delay_ms"] * scale, 2)
    if "loss" in fp:
        fp["loss"] = round(min(0.60, fp["loss"] * scale), 3)
    if fp:
        spec["params"] = fp

    # Optional explicit zone / power-domain override (keeps paired randomness if Random)
    if fault_target in ("FL", "FR", "RL", "RR"):
        spec["_explicit_zone"] = fault_target
    elif fault_target in ("PD1", "PD2"):
        spec["_explicit_pd"] = fault_target
    return spec


def _apply_target_override(sim: Sim, spec: dict[str, Any]) -> None:
    """Apply explicit target zone/power-domain if user pinned one in experiment config."""
    ez = spec.get("_explicit_zone")
    epd = spec.get("_explicit_pd")
    if ez and ez in sim.zi:
        zi = sim.zi[ez]
        sim.f_zone = zi
        sim.f_zones = [zi]
        tg = spec.get("target") or {}
        if "service_role" in tg:
            sim.f_svc = f"{tg['service_role']}_{ez.lower()}"
    elif epd:
        sim.f_zones = [sim.zi[z.id] for z in sim.A.zones.values() if z.power_domain == epd]
        if sim.f_zones:
            sim.f_zone = sim.f_zones[0]


def run_experiment_suite(
    cfg: dict[str, Any],
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run paired simulations across strategies and repetitions and compute real metrics.

    Returns ``(run_records, sample_timeseries_and_codes)`` where every number comes
    directly from ``zonal.sim.Sim`` without synthetic placeholders.
    """
    A = zconfig.load()
    P = deepcopy(zparams.load())
    P["sim"]["duration_s"] = float(cfg["duration_s"])
    if cfg.get("fault_start_s") is not None:
        P["sim"]["fault_start_s"] = float(cfg["fault_start_s"])

    # Optional subset of active services if configured (never alters physical wiring rules)
    n_services = int(cfg.get("n_services", len(A.services)))
    if n_services < len(A.services):
        keep_ids = list(A.services.keys())[:n_services]
        A.services = {k: A.services[k] for k in keep_ids}

    spec = build_fault_spec(
        fault_id=cfg["fault_id"],
        fault_target=cfg.get("fault_target", "Random (Paired Seed)"),
        severity=cfg.get("fault_severity", "Medium"),
    )

    strategies: list[str] = list(cfg["strategies"])
    reps = int(cfg["repetitions"])
    seed_start = int(cfg["seed_start"])
    total = len(strategies) * reps
    done = 0

    records: list[dict[str, Any]] = []
    # Store first-seed detailed traces per strategy for Page 7 timeline charts
    sample_traces: dict[str, dict[str, Any]] = {}

    for strat in strategies:
        for rep_idx in range(reps):
            seed = seed_start + rep_idx
            sim = Sim(A, deepcopy(spec), strat, seed, deepcopy(P))
            _apply_target_override(sim, spec)
            sim.run()
            run_sum, svc_rows = sim.summarize()

            # Compute metrics cleanly from Sim outputs
            affected_rows = [
                r for r in svc_rows if r["invalid_s"] > 0 or r["degraded_s"] > 0 or r["policy_s"] > 0
            ]
            target_rows = affected_rows if affected_rows else svc_rows

            rec_times = [r["recovery_s"] for r in target_rows if r["invalid_s"] > 0]
            mean_rec_s = float(np.mean(rec_times)) if rec_times else 0.0
            total_downtime_s = float(sum(r["invalid_s"] for r in svc_rows))

            post_s = max(1e-6, (sim.n - int(sim.t0 / sim.dt)) * sim.dt)
            if affected_rows:
                continuity_pct = float(
                    100.0 * (1.0 - np.mean([r["invalid_s"] for r in affected_rows]) / post_s)
                )
                ok_rate_pct = float(
                    100.0
                    * np.mean(
                        [1.0 if r["interruption_s"] <= r["max_downtime_s"] else 0.0 for r in affected_rows]
                    )
                )
            else:
                continuity_pct = 100.0
                ok_rate_pct = 100.0

            degraded_cnt = sum(1 for r in svc_rows if r["degraded_s"] > 0)
            shed_cnt = int(run_sum.get("shed", 0))

            rec = {
                "strategy": strat,
                "strategy_label": STRATEGY_LABELS.get(strat, strat),
                "seed": seed,
                "fault": run_sum["fault"],
                "fault_zone": run_sum["fault_zone"],
                "fault_service": run_sum["fault_service"],
                "recovery_time_s": round(mean_rec_s, 3),
                "downtime_s": round(total_downtime_s, 3),
                "continuity_pct": round(continuity_pct, 2),
                "recovery_rate_pct": round(ok_rate_pct, 2),
                "dmr_p0p1_pct": round(float(run_sum["dmr_p0p1"]) * 100.0, 3)
                if not np.isnan(run_sum["dmr_p0p1"])
                else 0.0,
                "dmr_all_pct": round(float(run_sum["dmr_all"]) * 100.0, 3)
                if not np.isnan(run_sum["dmr_all"])
                else 0.0,
                "cpu_mean_pct": round(float(run_sum["cpu_mean"]), 2),
                "mem_mean_pct": round(float(run_sum["mem_mean"]), 2),
                "cpu_overhead_pct": round(float(run_sum["standby_cpu"]), 2),
                "mem_overhead_pct": round(float(run_sum["standby_mem"]), 2),
                "net_overhead_mbps": round(float(run_sum["sync_mbps"]), 3),
                "migrations": int(run_sum["migrations"]),
                "degraded_count": int(degraded_cnt),
                "shed_count": int(shed_cnt),
                "failed_recoveries": int(run_sum["failed_migrations"]),
                "p0_interruption_s": round(float(run_sum["p0_interruption_s"]), 3),
                "p1_interruption_s": round(float(run_sum["p1_interruption_s"]), 3),
                "detection_s": (
                    round(float(run_sum["detection_s"]), 3)
                    if not np.isnan(run_sum["detection_s"])
                    else None
                ),
                "raw": {
                    "service_rows": svc_rows,
                    "oom_kills": int(run_sum.get("oom_kills", 0)),
                    "false_failovers": int(run_sum.get("false_failovers", 0)),
                    "false_declarations": int(run_sum.get("false_declarations", 0)),
                },
            }
            records.append(rec)

            if rep_idx == 0:
                sample_traces[strat] = {
                    "seed": seed,
                    "zids": list(sim.zids),
                    "sids": list(sim.sids),
                    "dt": float(sim.dt),
                    "t0": float(sim.t0),
                    "tick_rec": list(sim.tick_rec),
                    "codes": sim.codes[:, ::10].copy(),  # downsampled to 0.1 s for fast plotting
                    "log": list(sim.log),
                }

            done += 1
            if progress_cb is not None:
                progress_cb(done, total, f"Running {STRATEGY_LABELS.get(strat, strat)} (seed {seed})")

    return records, sample_traces
