# Fault-Resilient Service Continuation in a Zonal E/E Architecture — simulation testbed (Python)

M.Tech dissertation testbed. It models a 4-zone architecture (FL, FR, RL, RR) + central vehicle computer (CVC),
injects 12 fault types and compares four strategies:

| strategy | what it does |
|---|---|
| `none` | no recovery (reference to find which services a fault really affects) |
| `conventional` | same-node restart; fixed partner-zone backup; central heartbeat detection (3 x 100 ms); no feasibility check, no degradation |
| `proposed` | local health agents, fault classification F1–F6, recovery-feasibility check (capability, CPU/mem headroom, latency, **I/O reachability**), criticality-aware scored target selection, controlled degradation (shed P3/P4, degraded mode on CVC), verification, fail-back |
| `proposed_pred` | `proposed` + trend predictor (EMA + slope + time-to-failure) for proactive migration |

Phases: 1 model (`zonal/config.py`, `model.py`, `baseline.py`) · 2 fault injection (`zonal/sim.py`, `config/faults.yaml`) ·
3 recovery (strategies in `sim.py`) · 4 comparison and statistics (`scripts/run_campaign.py`, `analysis/analyze.py`).

## Requirements
Python >= 3.10 with `numpy scipy pandas matplotlib pyyaml tabulate`.
```
pip install numpy scipy pandas matplotlib pyyaml tabulate
```

See `TEST_REPORT.md` for the verification and campaign results produced in the build environment.

## Execution steps (from the project root)
```
# 0  consistency checks of the architecture + services model (19 checks)
python tests/validate_phase1.py

# 1  Phase 1: static model, dependency matrix, impact table, healthy baseline  -> results/phase1/
python scripts/run_phase1.py

# 2  verify the simulator (determinism, invariants, hand-checkable outcomes)
python tests/validate_full.py

# 3  Phase 2-4 campaign: 13 scenarios x 4 strategies x 30 seeds (+ weight-sensitivity study)
#    ~8 min on 2 cores; seeds are fixed (1000..1029), so results are reproducible
python scripts/run_campaign.py --seeds 30 --out results/campaign --workers 4 --sensitivity

# 4  statistics, tables, figures, SUMMARY.md
python analysis/analyze.py results/campaign
```
Quick smoke run: `python scripts/run_campaign.py --seeds 3 --out /tmp/c --workers 2 && python analysis/analyze.py /tmp/c`
(statistical tests need >= 5 paired seeds).

## Outputs (`results/campaign/`)
`runs.csv` one row per run · `services.csv` one row per run × service · `tables/summary_by_fault_strategy.csv` ·
`tables/paired_tests.csv` (Wilcoxon signed-rank on paired seeds, bootstrap CI of the difference, rank-biserial effect size,
Holm correction) · `tables/fisher_all_services_ok.csv` · `tables/fault_free_overhead.csv` (false positives and overhead from FREE runs) ·
`tables/predictor_summary.csv` · `tables/weight_sensitivity.csv` · `figures/F1..F5*.png` · `SUMMARY.md`.

## Key definitions
* **Affected set**: services whose output is invalid at some point in the `none` run of the same seed (same seed = same noise, bursts, fault time and target for every strategy, so comparisons are paired).
* **Recovery success**: longest interruption <= the service's `max_downtime_ms` in `config/services.yaml`.
* **Uncontrolled interruption**: time with no valid output. Degraded mode and policy-suspended services are valid but reported separately (`degraded_s`, `policy_s`) — shedding a service by policy is a loss of function, not "free".
* **Recoverability class**: A software only · B I/O dual-wired (wheel sensors reach the neighbouring zone) · C single-wired I/O (lost with its zone). Migration cannot restore lost physical I/O; such services go to a degraded mode instead.

## Changing assumptions
Everything numeric is an assumption in `config/*.yaml` (marked `[CALIBRATE]` where a testbed measurement should replace it):
timings, thresholds, standby footprints, wiring (`io_alt_zone`), priorities, score weights, fault parameters.
Replace values by measurements from a real testbed (e.g. CANoe/ECU-bench restart times) and re-run steps 3–4.

## Limitations (please read before quoting any number)
* Results are **simulation results under stated assumptions**, not vehicle or ECU measurements. Absolute times (restart, boot, switch-over) are prototype assumptions.
* Network, scheduler and thermal models are simple (first-order thermal, additive RTT, lognormal timings).
* The wiring assumption (only wheel sensors dual-wired) strongly shapes which services are recoverable; run a sensitivity study on it if you change the manifest.
* No claim of ISO 26262 / ASIL compliance is made or implied. Fault-injection scenarios are not a substitute for a safety case.
* Score weights are design choices; `--sensitivity` shows how outcomes depend on them.
