# Test report (run in the build environment; Python 3.13, numpy 2.5, scipy 1.18, pandas 3.0)

All numbers below were produced by the code in this archive; raw data are in `results/campaign/` (`runs.csv`, `services.csv`).
They are **simulation results under the assumptions in `config/*.yaml`**, not vehicle measurements.

## 1. Software verification
| test | result |
|---|---|
| `tests/validate_phase1.py` (architecture and service-manifest consistency) | 19/19 checks passed |
| `tests/validate_full.py` (determinism, paired environment, fault-free run, hand-checkable outcomes, I/O rules, ordering, predictor) | 26/26 checks passed |

Two logic defects were found by inspecting a first campaign and fixed before the final run: (a) services ping-ponged between zones because fail-back ignored an overloaded/alarmed home zone, (b) the predictor alarm un-latched and overwrote its own lead time. The numbers below are from the corrected code.

## 2. Campaign
13 scenarios x 4 strategies x 30 seeds (1000-1029) = 1560 runs; same seed = same noise, bursts, fault time and fault target for all strategies (paired). Plus a weight-sensitivity study (5 faults x 6 weight sets x 30 seeds = 900 runs of `proposed`). Wall time 144 s + 81 s on 2 cores.

### Longest interruption, median (p95), seconds — P0 wheel speed / P1 lighting
| fault | none | conventional | proposed |
|---|---|---|---|
| SVC-CRASH (wheel svc) | 60.1 / 0 | 0.06 (0.07) / 0 | 0.06 (0.07) / 0 |
| SVC-HANG (lamp svc) | 0 / 60.1 | 0 / 0.96 (1.22) | 0 / 0.40 (0.46) |
| MEM-PRS | 0 / 0 | 0.30 (0.40) / 0.30 (1.33) | 0.10 (0.10) / 0.10 (0.46) |
| LINK-DOWN | 20 / 20 | 0.30 (0.34) / 20 | 0.29 (0.34) / 0.29 (0.34) |
| CTRL-FAIL | 60.1 / 60.1 | 0.06 (0.07) / 60.1 | 0.06 (0.07) / 0.34 (0.39) |
| PWR-INT | 25.8 / 25.9 | 0.06 (0.07) / 25.2 | 0.06 (0.07) / 0.34 (0.39) |
| PHYS-DMG | 60.1 / 60.1 | 0.06 (0.07) / 60.1 | 0.06 (0.07) / 0.34 (0.39) |
| IO-LOSS (wheel sensor) | 60.1 / 0 | 60.1 / 0 | 0.40 (0.44) / 0 |
| NET-DLY | 20 / 20 | 20 / 20 | 0.90 / 0.90 |
(full table incl. CPU-OVL, NET-LOSS, CTRL-PRE: `results/campaign/tables/summary_by_fault_strategy.csv`)

### Share of post-fault time with valid output, affected services (mean of 30 runs)
CTRL-FAIL / PHYS-DMG: none 0.02 % , conventional 25 %, proposed 81 % (full or degraded function; the rest is policy-shed P3/P4 services and single-wired services in the destroyed zone that no strategy can restore).
PWR-INT: 57 % / 69 % / 91 %. LINK-DOWN: 67 % / 75 % / 93 %. NET-DLY: 67 % / 67 % / 99 %. CTRL-PRE: 42 % / 56 % / 89 % (proposed) / 89 % (predictive).

### Statistics
Paired Wilcoxon on per-seed continuity of the affected set, Holm-adjusted over 150 tests; bootstrap 95 % CI of the mean difference (`tables/paired_tests.csv`): e.g. CTRL-FAIL proposed vs conventional +0.563 [0.530, 0.605], p_holm < 1e-3 (rank-biserial 1.0). 65 of 150 tests have p_holm < 0.05. Fisher on "every affected service met its max downtime in the seed" is in `tables/fisher_all_services_ok.csv` (strict criterion: 0/30 for most strategies because low-priority services have tight max downtimes).

### Fault-free run (30 seeds, 80 s each)
No false declarations, alarms, failovers, shedding or deadline misses for any strategy. Overhead of redundancy vs `none` (mean over zones): mean zone CPU +6.7 percentage points (standbys 6.4 + agent), memory +5.2 pp, sync traffic ~10 Mbit/s total (hot/warm standbys; identical for conventional and proposed).

### Predictor (CTRL-PRE, 30 runs)
Alarm before controller failure in 100 % of runs; lead time median 6.4 s (min 5.9 s). Effect vs `proposed`: P0 longest interruption 0.06 -> 0.03 s, P1 0.34 -> 0.14 s, continuity +0.2 pp (p_holm < 1e-3). The benefit is small in this model because the heartbeat/standby path is already fast.

### Weight sensitivity
Valid-output share, P0/P1 interruption and deadline-miss ratio are **identical across all 6 weight sets** for CPU-OVL, CTRL-FAIL, CTRL-PRE, PHYS-DMG, PWR-INT (range 0.000). In these scenarios the target choice is decided by pre-provisioned standbys and feasibility, not by the score. The weights are therefore not tuned and not validated by this study; a scenario with several feasible targets and no ready standby would be needed to exercise them.

## 3. What the results do and do not show
* Largest effect: single-wired (class C) services after zone loss/power loss/link loss, where `proposed` switches to a defined degraded mode on the CVC (0.3 s) while `conventional` waits for the zone (up to 60 s) — a direct consequence of the I/O-feasibility check, not of faster detection.
* P0 wheel services are protected equally well by `conventional` and `proposed` here because both use a hot standby (0.06 s); the thesis claim cannot rest on P0 latency.
* `proposed` is not better everywhere: CPU-OVL recovery success is 44 % vs 19 % (conventional) and 28 % (none) with wide spread (only 9 of 30 seeds produce an affected service; borderline overload near the miss-model threshold); IO-LOSS and NET-DLY still exceed the services' max downtime (0.40 s, 0.90 s detection+switch) so strict "recovery success" is 0 % even though output validity is 99 %.
* NET-LOSS (5 % loss) has no effect on any strategy in this model.
* MEM-PRS: `proposed` keeps 100 % recovery success but sheds P3/P4 (valid-output but reduced function: 79 % full-or-degraded).
