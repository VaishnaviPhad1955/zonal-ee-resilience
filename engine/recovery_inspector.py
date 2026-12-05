"""8-stage recovery pipeline inspector connected directly to ``zonal.sim.Sim``."""
from __future__ import annotations

from typing import Any

from zonal.sim import CVC, DEG, FULL, NONE, POL, Sim

from engine.architecture_view import ZONE_LABELS, classify_zone_health

PIPELINE_STAGES = [
    ("1. Health Monitoring", "100 ms heartbeats, CPU/Mem/Temp/RTT/Loss & EMA trend monitoring"),
    ("2. Fault Detection & Classification", "Classify F1 Service, F2 Resource, F3 Network, F4 Controller, F5 Power, F6 I/O"),
    ("3. Service Impact Analysis", "Identify affected services ordered by criticality (P0 -> P4) & recoverability (A/B/C)"),
    ("4. Recovery Feasibility Checking", "Verify CPU, Memory, I/O reachability, Dependencies, Target Health & Deadline"),
    ("5. Criticality-Aware Target Selection", "Rank feasible candidate zones using multi-objective health/headroom/latency score"),
    ("6. Service Reallocation", "Execute hot/warm standby promotion, cold relocation, or failback"),
    ("7. Controlled Degradation", "Shed P3/P4 non-critical services or transition I/O-bound services to CVC degraded mode"),
    ("8. Recovery Verification", "Verify output validity, deadline-miss bounds, and target stability"),
]


def _classify_active_faults(sim: Sim) -> list[dict[str, str]]:
    """Infer active F1-F6 fault classifications directly from live Sim state."""
    findings = []
    dead_zones = [sim.zids[z] for z in range(sim.nz) if not sim.alive[z]]
    if len(dead_zones) >= 2:
        findings.append(
            {
                "code": "F5",
                "name": "Power Domain Loss",
                "detail": f"Multiple zones offline simultaneously: {', '.join(dead_zones)}",
            }
        )
    elif len(dead_zones) == 1:
        z_dead = dead_zones[0]
        zi = sim.zi[z_dead]
        cause = "Physical Damage" if sim.phys[zi] else "Controller Failure"
        findings.append(
            {
                "code": "F4",
                "name": f"Zone {cause}",
                "detail": f"Zone {z_dead} heartbeat & CAN side-channel lost",
            }
        )

    for zi, zid in enumerate(sim.zids):
        if sim.alive[zi] and (sim.link_down[zi] or sim.f3[zi]):
            findings.append(
                {
                    "code": "F3",
                    "name": "Network Link / Delay Degradation",
                    "detail": f"Zone {zid} {'link down' if sim.link_down[zi] else 'RTT/loss exceeded threshold'}",
                }
            )
        if sim.alive[zi] and sim.f2[zi]:
            findings.append(
                {
                    "code": "F2",
                    "name": "Resource Overload (CPU / Memory)",
                    "detail": f"Zone {zid} sustained CPU={sim.meas[zi, 0]:.1f}%, Mem={sim.meas[zi, 1]:.1f}%",
                }
            )
        if sim.alive[zi] and sim.alarm[zi]:
            findings.append(
                {
                    "code": "PRED",
                    "name": "Proactive Trend Alarm",
                    "detail": f"Zone {zid} approaching failure threshold (proactive evacuation triggered)",
                }
            )

    for s in sim.S:
        if s.proc in ("CRASHED", "HUNG"):
            findings.append(
                {
                    "code": "F1",
                    "name": f"Software Service {s.proc.title()}",
                    "detail": f"Service {s.id} ({s.cfg.priority}) in state {s.proc}",
                }
            )
        if s.io_failed:
            findings.append(
                {
                    "code": "F6",
                    "name": "Physical I/O Loss",
                    "detail": f"Sensor/actuator input lost for {s.id} -> migration cannot restore hardware",
                }
            )
    return findings


def evaluate_feasibility_matrix(sim: Sim, service_id: str) -> list[dict[str, Any]]:
    """Evaluate every candidate target zone for ``service_id`` across all 6 feasibility checks."""
    s = sim.by_id[service_id]
    c = s.cfg
    rows = []
    for zi, zid in enumerate(sim.zids):
        zc = sim.A.zones[zid]
        z_status, _ = classify_zone_health(sim, zi)
        is_current_host = s.host == zi

        # 1. Target zone healthy
        healthy_ok = bool(sim.alive[zi] and not sim.decl_lost[zi] and not sim.alarm[zi] and not sim.link_down[zi])
        # 2. Dependencies / capabilities satisfied
        deps_ok = set(c.needs) <= set(zc.capabilities)
        # 3. CPU & 4. Memory sufficient (including committed plans)
        cc, mc = sim._commit(zi)
        avail_cpu = max(0.0, zc.cpu_limit_pct - (float(sim.meas[zi, 0]) + cc))
        avail_mem = max(0.0, zc.mem_limit_pct - (float(sim.meas[zi, 1]) + mc))
        cpu_ok = (float(sim.meas[zi, 0]) + cc + c.cpu_pct) <= zc.cpu_limit_pct
        mem_ok = (float(sim.meas[zi, 1]) + mc + c.mem_pct) <= zc.mem_limit_pct
        # 5. Required I/O reachable
        g = sim.gateways(s)
        io_ok = (g is None) or any(
            (x == zi) or (not sim.link_down[x] and not sim.link_down[zi]) for x in g
        )
        # 6. Service compatibility / real-time deadline satisfied
        compat_ok = True
        if c.period_ms > 0:
            compat_ok = (c.wcet_ms + float(sim.meas[zi, 3])) <= c.deadline_ms

        all_ok = (not is_current_host) and healthy_ok and deps_ok and cpu_ok and mem_ok and io_ok and compat_ok
        score = round(sim._score(s, zi), 4) if all_ok else None

        blocker_reasons = []
        if is_current_host:
            blocker_reasons.append("Current host")
        if not healthy_ok:
            blocker_reasons.append(f"Zone {z_status}")
        if not deps_ok:
            blocker_reasons.append(f"Missing capability {set(c.needs) - set(zc.capabilities)}")
        if not cpu_ok:
            blocker_reasons.append(f"CPU headroom {avail_cpu:.1f}% < {c.cpu_pct:.1f}%")
        if not mem_ok:
            blocker_reasons.append(f"Mem headroom {avail_mem:.1f}% < {c.mem_pct:.1f}%")
        if not io_ok:
            blocker_reasons.append("Physical I/O unreachable")
        if not compat_ok:
            blocker_reasons.append("WCET + RTT > deadline")

        rows.append(
            {
                "Candidate Zone": ZONE_LABELS.get(zid, zid),
                "Zone ID": zid,
                "Zone Healthy": healthy_ok,
                "CPU Sufficient": cpu_ok,
                "Memory Sufficient": mem_ok,
                "I/O Reachable": io_ok,
                "Dependencies Met": deps_ok,
                "Deadline/Compat OK": compat_ok,
                "Feasible": all_ok,
                "Score": score,
                "Avail CPU (%)": round(avail_cpu, 1),
                "Avail Mem (%)": round(avail_mem, 1),
                "Notes": "FEASIBLE" if all_ok else "; ".join(blocker_reasons),
            }
        )
    return rows


def inspect_recovery_pipeline(sim: Sim) -> dict[str, Any]:
    """Build a complete 8-stage recovery inspection report from live ``Sim`` state."""
    t_now = float(getattr(sim, "t_now", 0.0))
    fault_findings = _classify_active_faults(sim)

    impacted = []
    reallocated = []
    degraded_or_shed = []
    pending_plans = []
    unrecovered = []

    for s in sorted(sim.S, key=lambda q: (q.prio, q.id)):
        code = sim.out_code(s, t_now)
        host_name = "CVC" if s.host == CVC else sim.zids[s.host]
        home_name = sim.zids[s.home]

        if s.plan is not None:
            tgt = "CVC" if s.plan["target"] == CVC else sim.zids[s.plan["target"]]
            pending_plans.append(
                {
                    "Service": s.id,
                    "Priority": s.cfg.priority,
                    "Action": s.plan["kind"],
                    "From": host_name,
                    "To": tgt,
                    "Mode": s.plan["mode"],
                    "Ready At (s)": round(s.plan["ready"], 2),
                }
            )

        if s.host != s.home and s.proc == "RUN" and s.mode == "FULL":
            reallocated.append(
                {
                    "Service": s.id,
                    "Priority": s.cfg.priority,
                    "Home": home_name,
                    "Current Host": host_name,
                    "Class": s.cfg.recoverability,
                }
            )

        if s.proc == "STOPPED" or s.mode == "DEG":
            degraded_or_shed.append(
                {
                    "Service": s.id,
                    "Priority": s.cfg.priority,
                    "Host": host_name,
                    "State": s.policy if s.proc == "STOPPED" else "DEGRADED",
                    "Mode": s.cfg.degraded_mode,
                    "Reason": (
                        "Policy shed (resource protection)"
                        if s.proc == "STOPPED"
                        else "Physical I/O unreachable / link fallback"
                    ),
                }
            )

        if code == NONE or s.proc in ("CRASHED", "HUNG", "HOSTDOWN"):
            unrecovered.append(
                {
                    "Service": s.id,
                    "Priority": s.cfg.priority,
                    "Home": home_name,
                    "Host": host_name,
                    "Process": s.proc,
                    "Class": s.cfg.recoverability,
                }
            )

        if s.host != s.home or code != FULL or s.plan is not None:
            impacted.append(
                {
                    "Service": s.id,
                    "Priority": s.cfg.priority,
                    "Class": s.cfg.recoverability,
                    "Home": home_name,
                    "Host": host_name,
                    "Process": s.proc,
                    "Mode": s.policy if s.proc == "STOPPED" else s.mode,
                    "I/O Reachable": sim.io_ok(s, s.host),
                }
            )

    # Determine active pipeline stage summary
    if not fault_findings and not impacted and not pending_plans:
        current_stage_idx = 0
        current_stage_detail = "Nominal monitoring active (no active faults detected)."
    elif unrecovered and pending_plans:
        current_stage_idx = 5
        current_stage_detail = f"Executing {len(pending_plans)} planned reallocation/recovery action(s)."
    elif unrecovered and not pending_plans:
        current_stage_idx = 3 if sim.monitor_on else 2
        current_stage_detail = (
            "Analyzing impacted services & checking feasibility / awaiting detection threshold."
            if sim.monitor_on
            else "Monitoring disabled under 'none' strategy (no recovery planned)."
        )
    elif degraded_or_shed and not unrecovered:
        current_stage_idx = 6
        current_stage_detail = f"Controlled degradation active ({len(degraded_or_shed)} service(s) degraded/shed); critical services preserved."
    else:
        current_stage_idx = 7
        current_stage_detail = "Recovery verified — all active services producing valid outputs."

    stage_statuses = []
    for idx, (title, desc) in enumerate(PIPELINE_STAGES):
        if idx < current_stage_idx:
            st_label = "Completed"
        elif idx == current_stage_idx:
            st_label = "Active"
        else:
            st_label = "Standby"
        stage_statuses.append({"stage": title, "description": desc, "status": st_label})

    return {
        "t_now": round(t_now, 2),
        "strategy": sim.strat,
        "current_stage_idx": current_stage_idx,
        "current_stage": PIPELINE_STAGES[current_stage_idx][0],
        "current_stage_detail": current_stage_detail,
        "stages": stage_statuses,
        "fault_findings": fault_findings,
        "impacted_services": impacted,
        "pending_plans": pending_plans,
        "reallocated": reallocated,
        "degraded_or_shed": degraded_or_shed,
        "unrecovered": unrecovered,
        "counters": dict(sim.cnt),
        "recent_logs": list(sim.log[-30:])[::-1],
    }
