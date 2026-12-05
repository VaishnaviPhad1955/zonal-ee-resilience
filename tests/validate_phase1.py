"""Self-checks for Phase 1.  Run: python3 tests/validate_phase1.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from zonal import config, model, baseline

fails = 0
def check(c, msg):
    global fails
    print(("PASS  " if c else "FAIL  ") + msg); fails += (not c)

A = config.load()
check(len(A.zones) == 4 and len(A.services) == 16, "4 zones, 16 services loaded")
check(all(s.wcet_ms <= s.deadline_ms for s in A.services.values() if s.period_ms > 0), "WCET <= deadline for every periodic service")
for z in A.zones.values():
    c = z.os_cpu_pct + sum(s.cpu_pct for s in A.services_in(z.id))
    check(c < z.cpu_limit_pct, f"zone {z.id}: nominal CPU {c:.0f}% below limit {z.cpu_limit_pct:.0f}%")

# wrong specification must be rejected
bad = config.load()
bad.services["wheel_front"].wcet_ms = 99
try:
    config.validate(bad); ok = False
except AssertionError:
    ok = True
check(ok, "validator rejects WCET > deadline")

# static impact: hand-checkable cases
T = model.failure_impact(A, "controller", "FRONT").set_index("service")
check(T.loc["wheel_front", "outcome"] == "relocate_alt_io", "FRONT controller loss: wheel_front recoverable via dual-wired I/O on REAR")
check(T.loc["lamp_front", "outcome"] == "degrade_io_lost", "FRONT controller loss: single-wired lamp cannot be recovered by migration")
check(T.loc["diag_front", "outcome"] == "relocate", "FRONT controller loss: software-only diagnostics relocatable")
P = model.failure_impact(A, "physical", "FRONT").set_index("service")
check(P.loc["wheel_front", "outcome"] == "degrade_io_lost", "physical damage: dual-wiring does NOT save the sensor in the damaged region")
check(set(model.failure_impact(A, "power", "PD1").service) == {s.id for s in A.services.values() if A.zones[s.zone].power_domain == "PD1"},
      "power domain PD1 takes down exactly the zones on PD1")
N = model.failure_impact(A, "network", "DRIVER")
check((N.outcome == "local_fallback").all(), "network fault: zone isolated, no migration claimed")

# healthy baseline
ts, zs, ss = baseline.run_baseline(A, minutes=5, seed=7)
ts2, _, _ = baseline.run_baseline(A, minutes=5, seed=7)
check(ts.equals(ts2), "baseline deterministic for a fixed seed")
check(np.nanmax(ss.deadline_miss_ratio.values) == 0.0, "healthy baseline: zero deadline misses")
for z in A.zones.values():
    nom = z.os_cpu_pct + sum(s.cpu_pct for s in A.services_in(z.id))
    m = zs[(zs.zone == z.id) & (zs.metric == "CPU")]["mean"].iloc[0]
    check(abs(m - nom) < 3.5, f"zone {z.id}: baseline mean CPU {m:.1f}% near nominal {nom:.0f}% (bursts add a little)")
check((zs[zs.metric == "TEMP"]["max"] < 85).all(), "healthy baseline: temperatures below warning threshold")
print(f"\n==== {fails} check(s) failed ====")
sys.exit(1 if fails else 0)
