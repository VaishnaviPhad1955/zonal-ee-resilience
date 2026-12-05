"""Interactive simulation wrapper around ``zonal.sim.Sim`` for dashboard control."""
from __future__ import annotations

import math
from copy import deepcopy
from typing import Any

from zonal import config as zconfig
from zonal import params as zparams
from zonal.sim import CVC, DEG, FULL, IMP, NONE, POL, Sim

from engine.architecture_view import ZONE_LABELS, classify_zone_health

CRITICALITY_LABELS = {
    "P0": "P0 — Safety-Critical",
    "P1": "P1 — High Essential",
    "P2": "P2 — Operational",
    "P3": "P3 — Comfort",
    "P4": "P4 — Best-Effort",
}

RECOVERABILITY_LABELS = {
    "A": "Movable (Software-Only)",
    "B": "Movable (Dual-Wired Physical I/O)",
    "C": "Non-Relocatable I/O (Single-Wired -> Degrade on Loss)",
}

OUT_LABELS = {
    NONE: "FAILED / NO OUTPUT",
    FULL: "FULL",
    DEG: "DEGRADED",
    POL: "POLICY STOPPED",
    IMP: "IMPAIRED (MISSES)",
}


class InteractiveSim:
    """Manages a live step-able ``Sim`` instance with telemetry history and live fault injection."""

    def __init__(
        self,
        strategy: str = "proposed",
        seed: int = 1000,
        fault_id: str = "FREE",
        duration_s: float = 80.0,
    ) -> None:
        self.arch = zconfig.load()
        self.params = deepcopy(zparams.load())
        self.params["sim"]["duration_s"] = float(duration_s)
        self.faults = zparams.load_faults()
        self.strategy = strategy
        self.seed = int(seed)
        self.fault_id = fault_id if fault_id in self.faults else "FREE"
        self.running = False
        self.paused = False
        self.history: list[dict[str, Any]] = []
        self.injected_events: list[dict[str, Any]] = []
        self.last_seen_log_idx: int = 0
        self.demo_active: bool = False
        self.reset(strategy=self.strategy, seed=self.seed, fault_id=self.fault_id, duration_s=duration_s)

    def reset(
        self,
        strategy: str | None = None,
        seed: int | None = None,
        fault_id: str | None = None,
        duration_s: float | None = None,
    ) -> None:
        """Create a fresh ``Sim`` instance initialized at ``t = 0.0 s``."""
        if strategy is not None:
            self.strategy = strategy
        if seed is not None:
            self.seed = int(seed)
        if fault_id is not None and fault_id in self.faults:
            self.fault_id = fault_id
        if duration_s is not None:
            self.params["sim"]["duration_s"] = float(duration_s)

        fault_spec = deepcopy(self.faults[self.fault_id])
        self.sim = Sim(self.arch, fault_spec, self.strategy, self.seed, deepcopy(self.params))
        self.current_step = 0
        self.sim.t_now = 0.0
        self.running = False
        self.paused = False
        self.history = []
        self.injected_events = []
        self.last_seen_log_idx = 0
        self.demo_active = False
        self.sim._plant(0, 0.0)
        self.sim.t_now = 0.0
        self._record_tick(0.0)

    def _record_tick(self, t: float) -> None:
        """Capture per-zone and service-state telemetry snapshot at simulation time ``t``."""
        sim = self.sim
        row: dict[str, Any] = {"t_s": round(t, 2)}
        active = degraded = stopped = failed = 0
        for s in sim.S:
            c = sim.out_code(s, t)
            if c == FULL:
                active += 1
            elif c == DEG:
                degraded += 1
            elif c == POL or s.proc == "STOPPED":
                stopped += 1
            else:
                failed += 1
        row["active_services"] = active
        row["degraded_services"] = degraded
        row["stopped_services"] = stopped
        row["failed_services"] = failed

        for zi, zid in enumerate(sim.zids):
            cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi])
            st, _ = classify_zone_health(sim, zi)
            row[f"{zid}_cpu"] = round(cpu, 2)
            row[f"{zid}_mem"] = round(mem, 2)
            row[f"{zid}_temp"] = round(temp, 2)
            row[f"{zid}_rtt"] = round(rtt, 3)
            row[f"{zid}_loss_pct"] = round(loss * 100.0, 2)
            row[f"{zid}_alive"] = bool(sim.alive[zi])
            row[f"{zid}_hb_miss"] = int(sim.hb_miss[zi])
            row[f"{zid}_status"] = st
        self.history.append(row)

    def step_seconds(self, seconds: float) -> dict[str, Any]:
        """Advance the underlying discrete-time simulator by ``seconds``."""
        steps = max(1, int(round(seconds / self.sim.dt)))
        end_step = min(self.sim.n, self.current_step + steps)
        dt = self.sim.dt
        tn = self.sim.tick_n
        i0 = int(self.sim.t0 / dt)

        for k in range(self.current_step, end_step):
            t = k * dt
            self.sim.t_now = t
            self.sim._events(t)
            if k % tn == 0:
                ti = k // tn
                self.sim._plant(ti, t)
                self.sim._monitor(ti, t)
                self.sim._predict(ti, t)
                self.sim._track_health(t)
                self.sim._decide(ti, t)
            self.sim._hot_watchdog(t)
            self.sim._progress(t)
            for j, s in enumerate(self.sim.S):
                c = self.sim.out_code(s, t)
                self.sim.codes[j, k] = c
                if k >= i0 and s.cfg.period_ms > 0 and c != POL:
                    jobs = dt / (s.cfg.period_ms / 1000.0)
                    self.sim.tot_jobs[j] += jobs
                    self.sim.miss_jobs[j] += jobs * (
                        1.0
                        if c == NONE
                        else (
                            s.pmiss
                            if c in (FULL, IMP)
                            else (s.pmiss if s.mode == "DEG" and s.pmiss > 0 and s.host != CVC else 0.0)
                        )
                    )
            if k % tn == 0 and k > 0:
                self._record_tick(t)

        self.current_step = end_step
        self.sim.t_now = self.current_step * dt
        if end_step > 0 and (not self.history or abs(self.history[-1]["t_s"] - round(self.sim.t_now, 2)) > 1e-6):
            self._record_tick(self.sim.t_now)

        if self.current_step >= self.sim.n:
            self.running = False

        return {
            "t_now": round(self.sim.t_now, 2),
            "step": self.current_step,
            "total_steps": self.sim.n,
            "finished": self.current_step >= self.sim.n,
        }

    def inject_fault_now(
        self,
        fault_kind: str,
        target_zone: str,
        severity: str = "High",
        duration_s: float | None = 20.0,
        intensity: dict[str, Any] | None = None,
        target_service: str | None = None,
    ) -> dict[str, Any]:
        """Inject a live fault into the running ``Sim`` instance at ``t_now``."""
        sim = self.sim
        t_now = float(getattr(sim, "t_now", 0.0))

        # Ensure remaining duration allows observing the fault
        min_needed = (duration_s or 20.0) + 15.0
        if t_now + min_needed > sim.n * sim.dt:
            extra_steps = int(round((t_now + min_needed - sim.n * sim.dt) / sim.dt)) + 100
            new_n = sim.n + extra_steps
            import numpy as np
            pad_codes = np.zeros((sim.ns, extra_steps), dtype=np.int8)
            sim.codes = np.hstack([sim.codes, pad_codes])
            nt_needed = new_n // sim.tick_n + 5
            if nt_needed > sim.nz_cpu.shape[0]:
                add_nt = nt_needed - sim.nz_cpu.shape[0]
                rng = np.random.default_rng(self.seed + new_n)
                d = sim.A.raw["zone_defaults"]
                sim.nz_cpu = np.vstack([sim.nz_cpu, rng.normal(0, d["cpu_noise_sigma"], (add_nt, sim.nz))])
                sim.nz_mem = np.vstack([sim.nz_mem, rng.normal(0, d["mem_noise_sigma"], (add_nt, sim.nz))])
                sim.nz_tmp = np.vstack([sim.nz_tmp, rng.normal(0, d["temp_noise_sigma"], (add_nt, sim.nz))])
                sim.nz_rtt = np.vstack([sim.nz_rtt, rng.normal(0, sim.A.raw["network"]["rtt_noise_ms"], (add_nt, sim.nz))])
                sim.burst = np.vstack([sim.burst, np.zeros((add_nt, sim.nz))])
            sim.n = new_n

        zi = sim.zi[target_zone]
        sim.kind = fault_kind
        sim.t0 = t_now
        sim.dur = duration_s
        sim.t1 = math.inf if duration_s is None else t_now + float(duration_s)
        sim.fp = dict(intensity or {})
        sim.F = {
            "id": f"LIVE-{fault_kind.upper()}",
            "kind": fault_kind,
            "duration_s": duration_s,
            "params": sim.fp,
        }

        # Clear one-shot event latches so _events(t) triggers cleanly
        for attr in ("_fired", "_zset"):
            if hasattr(sim, attr):
                delattr(sim, attr)

        if fault_kind == "power_int":
            pd_id = sim.A.zones[target_zone].power_domain
            sim.f_zones = [sim.zi[z.id] for z in sim.A.zones.values() if z.power_domain == pd_id]
            sim.f_zone = zi
            sim.f_svc = None
            target_label = f"{pd_id} ({', '.join(sim.zids[i] for i in sim.f_zones)})"
        elif fault_kind in ("svc_crash", "svc_hang", "io_loss"):
            if target_service and target_service in sim.by_id:
                svc_id = target_service
            else:
                # Pick highest-criticality running service on target_zone
                cands = sorted(
                    [s for s in sim.S if s.home == zi or s.host == zi],
                    key=lambda q: q.prio,
                )
                svc_id = cands[0].id if cands else sim.S[0].id
            sim.f_svc = svc_id
            sim.f_zone = zi
            sim.f_zones = [zi]
            target_label = f"{svc_id} @ {target_zone}"
        else:
            sim.f_zone = zi
            sim.f_zones = [zi]
            sim.f_svc = None
            target_label = target_zone

        # Advance 0.1 s so the event triggers immediately in the simulator
        self.step_seconds(0.1)

        event = {
            "sim_time_s": round(t_now, 2),
            "fault_kind": fault_kind,
            "target": target_label,
            "severity": severity,
            "duration_s": duration_s,
            "intensity": sim.fp,
            "strategy": sim.strat,
        }
        self.injected_events.append(event)
        return event

    def get_service_snapshots(self) -> list[dict[str, Any]]:
        """Return detailed status, resource, dependency, and eligibility records for all services."""
        sim = self.sim
        t_now = float(getattr(sim, "t_now", 0.0))
        rows = []
        for s in sim.S:
            c = s.cfg
            host_name = "CVC" if s.host == CVC else sim.zids[s.host]
            home_name = sim.zids[s.home]
            code = sim.out_code(s, t_now)
            io_path = "None (Software-Only)"
            if c.io_zone and c.io_alt_zone:
                io_path = f"{c.io_zone} (Primary) / {c.io_alt_zone} (Dual-Wired)"
            elif c.io_zone:
                io_path = f"{c.io_zone} (Single-Wired)"

            plan_str = "None"
            if s.plan:
                tgt = "CVC" if s.plan["target"] == CVC else sim.zids[s.plan["target"]]
                plan_str = f"{s.plan['kind']} -> {tgt} (@ {s.plan['ready']:.2f} s)"

            rows.append(
                {
                    "Service": s.id,
                    "Home Zone": ZONE_LABELS.get(home_name, home_name),
                    "Home ID": home_name,
                    "Current Zone": "CVC (Supervisor)" if host_name == "CVC" else ZONE_LABELS.get(host_name, host_name),
                    "Host ID": host_name,
                    "Criticality": c.priority,
                    "Criticality Detail": CRITICALITY_LABELS.get(c.priority, c.priority),
                    "CPU (%)": c.cpu_pct,
                    "Mem (%)": c.mem_pct,
                    "Period (ms)": c.period_ms,
                    "Deadline (ms)": c.deadline_ms,
                    "WCET (ms)": c.wcet_ms,
                    "Required I/O": io_path,
                    "io_zone": c.io_zone,
                    "io_alt_zone": c.io_alt_zone,
                    "Dependencies (Caps)": ", ".join(c.needs),
                    "Backup Type": c.backup,
                    "Standby Zone": (
                        "CVC"
                        if s.sb_zone == CVC
                        else (sim.zids[s.sb_zone] if s.sb_zone is not None else "None")
                    ),
                    "Standby Ready": bool(s.sb_ready),
                    "Process State": s.proc,
                    "Mode": s.policy if s.proc == "STOPPED" else s.mode,
                    "Output Status": OUT_LABELS.get(code, str(code)),
                    "Miss Prob (%)": round(s.pmiss * 100.0, 1),
                    "Recoverability Class": c.recoverability,
                    "Migration Eligibility": RECOVERABILITY_LABELS[c.recoverability],
                    "Movable Software": c.recoverability in ("A", "B"),
                    "Degraded Mode": c.degraded_mode,
                    "Max Downtime (ms)": c.max_downtime_ms,
                    "Pending Plan": plan_str,
                    "I/O Reachable": bool(sim.io_ok(s, s.host)),
                }
            )
        return rows
