#!/usr/bin/env python3
"""Phase 2-4 experiment campaign: faults x strategies x seeds (+ optional weight-sensitivity study).

Usage:  python scripts/run_campaign.py --seeds 30 --out results/campaign [--workers 4] [--sensitivity]
Writes: runs.csv (one row per run), services.csv (one row per run x service), sensitivity_runs.csv
Same seed = same environment (noise, bursts, fault time/target) for every strategy -> paired comparison.
"""
import argparse, os, sys, time
from multiprocessing import Pool
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from zonal import config, params                      # noqa: E402
from zonal.sim import Sim, STRATS                      # noqa: E402

_A = _P = _F = None


def _init():
    global _A, _P, _F
    _A, _P, _F = config.load(), params.load(), params.load_faults()


def _one(job):
    fid, strat, seed, wtag, w = job
    r, rows = Sim(_A, _F[fid], strat, seed, _P, weights=w).run().summarize()
    r["wtag"] = wtag
    for x in rows:
        x.update(fault=fid, strategy=strat, seed=seed, wtag=wtag)
    return r, rows


WEIGHT_SETS = {
    "default":   None,
    "equal":     dict(health=.20, headroom=.20, latency=.20, utilization=.20, migration=.20),
    "health":    dict(health=.50, headroom=.15, latency=.15, utilization=.10, migration=.10),
    "headroom":  dict(health=.15, headroom=.45, latency=.15, utilization=.15, migration=.10),
    "latency":   dict(health=.15, headroom=.15, latency=.45, utilization=.15, migration=.10),
    "migration": dict(health=.15, headroom=.15, latency=.15, utilization=.10, migration=.45),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--seed0", type=int, default=1000)
    ap.add_argument("--out", default=str(ROOT / "results" / "campaign"))
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--faults", default="all")
    ap.add_argument("--sensitivity", action="store_true")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    F = params.load_faults()
    fids = list(F) if a.faults == "all" else a.faults.split(",")
    seeds = range(a.seed0, a.seed0 + a.seeds)
    jobs = [(f, s, sd, "default", None) for f in fids for s in STRATS for sd in seeds]
    t = time.time()
    with Pool(a.workers, initializer=_init) as pool:
        res = pool.map(_one, jobs, chunksize=8)
        runs = pd.DataFrame([r for r, _ in res]); svc = pd.DataFrame([x for _, rows in res for x in rows])
        runs.to_csv(out / "runs.csv", index=False); svc.to_csv(out / "services.csv", index=False)
        print(f"campaign: {len(jobs)} runs in {time.time() - t:.0f} s -> {out}")
        if a.sensitivity:
            sj = [(f, "proposed", sd, k, w) for f in ("CTRL-FAIL", "PWR-INT", "CPU-OVL", "CTRL-PRE", "PHYS-DMG")
                  for k, w in WEIGHT_SETS.items() for sd in seeds]
            sres = pool.map(_one, sj, chunksize=8)
            pd.DataFrame([r for r, _ in sres]).to_csv(out / "sensitivity_runs.csv", index=False)
            print(f"sensitivity: {len(sj)} runs")


if __name__ == "__main__":
    main()
