#!/usr/bin/env python3
"""Verification of the simulator (Phase 2-4 engine): determinism, invariants, hand-checkable outcomes.
Usage: python tests/validate_full.py      -> prints PASS/FAIL per check, exit code 1 on any failure."""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from zonal import config, params
from zonal.sim import Sim, STRATS, FULL, DEG, POL, NONE

A, P, F = config.load(), params.load(), params.load_faults()
res = []


def check(name, ok, detail=""):
    res.append(ok); print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if detail else ""))


def run(fid, strat, seed=7):
    s = Sim(A, F[fid], strat, seed, P).run(); r, rows = s.summarize()
    return s, r, {x["service"]: x for x in rows}


# 1 determinism ---------------------------------------------------------------------------
a = Sim(A, F["CTRL-FAIL"], "proposed", 3, P).run(); b = Sim(A, F["CTRL-FAIL"], "proposed", 3, P).run()
check("determinism: same seed -> identical output codes", np.array_equal(a.codes, b.codes))
c = Sim(A, F["CTRL-FAIL"], "proposed", 4, P).run()
check("different seed -> different environment", c.t0 != a.t0)
# 2 common environment ----------------------------------------------------------------------
env = {st: Sim(A, F["CTRL-FAIL"], st, 11, P) for st in STRATS}
check("paired design: fault time and target identical for all strategies",
      len({(round(e.t0, 9), e.f_zone) for e in env.values()}) == 1)
# 3 fault-free ------------------------------------------------------------------------------
bad = []
for st in STRATS:
    for sd in range(1, 11):
        s, r, rows = run("FREE", st, sd)
        if any(x["invalid_s"] > 0 for x in rows.values()) or r["false_declarations"] or r["alarms"] or r["false_failovers"] or r["shed"]:
            bad.append((st, sd))
check("fault-free: no outage, false declaration, alarm, failover or shedding (4 strategies x 10 seeds)", not bad, str(bad[:3]))
# 4 no recovery arm ---------------------------------------------------------------------------
s, r, rows = run("SVC-CRASH", "none"); tgt = s.f_svc
check("none-arm: crashed service never recovers", not rows[tgt]["recovered"] and rows[tgt]["interruption_s"] > 50)
check("none-arm: only the faulty service is affected",
      all(x["invalid_s"] == 0 for k, x in rows.items() if k != tgt))
# 5 hot standby ----------------------------------------------------------------------------------
for st in ("conventional", "proposed", "proposed_pred"):
    s, r, rows = run("SVC-CRASH", st)
    check(f"hot standby masks wheel-service crash within 0.1 s ({st})", rows[s.f_svc]["interruption_s"] <= 0.10, f"{rows[s.f_svc]['interruption_s']:.2f} s")
# 6 physical-I/O rule --------------------------------------------------------------------------------
for fid in ("PHYS-DMG", "CTRL-FAIL"):
    for st in STRATS:
        s, r, rows = run(fid, st); z = s.zids[s.f_zone]
        cl = [k for k, x in rows.items() if x["cls"] == "C" and x["zone"] == z]
        full_after = {k: rows[k]["full_s"] for k in cl}
        check(f"{fid}/{st}: single-wired I/O services of the lost zone never return to FULL function",
              all(v < 0.2 for v in full_after.values()), str({k: round(v, 2) for k, v in full_after.items()}))
for st in STRATS:
    s, r, rows = run("IO-LOSS", st); x = rows[s.f_svc]
    check(f"IO-LOSS/{st}: migration never restores a lost sensor (no FULL after the loss)", x["full_s"] < 0.05)
# 7 expected design properties (outcomes of the modelled assumptions, not code invariants) --------------
def mean_valid(fid, st, n=10):
    return np.mean([run(fid, st, sd)[1]["p0p1_valid_frac"] for sd in range(100, 100 + n)])
for fid in ("CTRL-FAIL", "PWR-INT", "PHYS-DMG", "LINK-DOWN"):
    mp, mc, mn = mean_valid(fid, "proposed"), mean_valid(fid, "conventional"), mean_valid(fid, "none")
    check(f"{fid}: valid-output share P0+P1  proposed >= conventional >= none", mp >= mc - 1e-9 and mc >= mn - 1e-9, f"{mp:.3f} / {mc:.3f} / {mn:.3f}")
# 8 predictor leads the failure ---------------------------------------------------------------------------
leads = [run("CTRL-PRE", "proposed_pred", sd)[1]["alarm_lead_s"] for sd in range(200, 215)]
check("predictor: alarm raised before controller failure in 15/15 runs", all(np.isfinite(x) and x > 0 for x in leads), f"min lead {np.nanmin(leads):.1f} s")
print(f"\n{sum(res)}/{len(res)} checks passed"); sys.exit(0 if all(res) else 1)
