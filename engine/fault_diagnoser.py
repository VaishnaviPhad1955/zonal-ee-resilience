"""Multi-Signal Root-Cause Fault Diagnosis & Disambiguation Engine (Project USP).

Given the live health vector of each zone:
    H_i(t) = {CPU_i, MEM_i, TEMP_i, RTT_i, LOSS_i, HB_i, CAN_i, DMR_i}
this module determines *why* a zone or service failed, distinguishes look-alike
faults (e.g., Ethernet link isolation vs. ECU crash, single-ECU crash vs.
power-domain outage, software fault vs. physical I/O damage), and explains the
exact evidence signature and recovery prescription.
"""
from __future__ import annotations

from typing import Any

from zonal.sim import Sim

from engine.architecture_view import ZONE_LABELS


def diagnose_root_causes(sim: Sim) -> dict[str, Any]:
    """Analyze live ``Sim`` state and return structured root-cause diagnoses."""
    t_now = float(getattr(sim, "t_now", 0.0))
    dp = sim.P["detect"]
    diagnoses: list[dict[str, Any]] = []

    dead_zones = [zi for zi in range(sim.nz) if not sim.alive[zi]]
    dead_by_pd: dict[str, list[str]] = {}
    for zi in dead_zones:
        zid = sim.zids[zi]
        pd_id = sim.A.zones[zid].power_domain
        dead_by_pd.setdefault(pd_id, []).append(zid)

    # 1. F5 Correlated Power Domain Failure (>=2 zones in same power domain down)
    power_diagnosed_zones: set[str] = set()
    for pd_id, zlist in dead_by_pd.items():
        if len(zlist) >= 2:
            power_diagnosed_zones.update(zlist)
            zi0 = sim.zi[zlist[0]]
            cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi0])
            diagnoses.append(
                {
                    "fault_code": "F5-POWER",
                    "category": "Power Domain Outage",
                    "target": f"{pd_id} ({', '.join(zlist)})",
                    "root_cause": (
                        f"Simultaneous loss of Ethernet heartbeat and CAN side-channel across all zones "
                        f"sharing power domain {pd_id} ({', '.join(zlist)})."
                    ),
                    "distinguishing_rule": (
                        "Correlated multi-zone dropout on a single power domain separates F5 Power Loss "
                        "from single-ECU F4 Controller Failure."
                    ),
                    "evidence": (
                        f"HB misses={sim.hb_miss[zi0]}, CAN=DEAD, Affected Zones={len(zlist)}, "
                        f"Last CPU={cpu:.1f}%, Last Temp={temp:.1f}°C"
                    ),
                    "confidence_pct": 98,
                    "recommended_action": (
                        "Reallocate dual-wired (Class B) & software-only (Class A) services to surviving "
                        "power-domain zones; transition Class C I/O services to CVC Controlled Degradation."
                    ),
                }
            )

    # 2. Per-zone diagnoses (F4 Controller/Physical, F3 Network, F2 Resource, Predictive)
    for zi, zid in enumerate(sim.zids):
        zlabel = ZONE_LABELS.get(zid, zid)
        cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi])
        loss_pct = loss * 100.0
        hosted = [s for s in sim.S if s.host == zi]
        mean_dmr = (
            sum(s.pmiss for s in hosted) / len(hosted) * 100.0 if hosted else 0.0
        )
        can_state = "ALIVE" if sim.alive[zi] else "DEAD"

        if not sim.alive[zi] and zid not in power_diagnosed_zones:
            if sim.phys[zi]:
                diagnoses.append(
                    {
                        "fault_code": "F6-PHYS",
                        "category": "Physical Zone / Harness Damage",
                        "target": zlabel,
                        "root_cause": (
                            f"{zlabel} suffered physical hardware/harness loss — local ECU, sensors, "
                            "and dual-wired taps in that physical region are damaged."
                        ),
                        "distinguishing_rule": (
                            "Physical damage signature: Ethernet HB=LOST, CAN=DEAD, and local physical "
                            "region flags prevent false recovery claims via migration."
                        ),
                        "evidence": f"HB=LOST ({sim.hb_miss[zi]}), CAN={can_state}, PhysDamage=True",
                        "confidence_pct": 97,
                        "recommended_action": (
                            "Relocate only pure software (Class A) services; switch I/O-dependent services "
                            "to defined Controlled Degradation on CVC."
                        ),
                    }
                )
            else:
                diagnoses.append(
                    {
                        "fault_code": "F4-CTRL",
                        "category": "Zone Controller Failure",
                        "target": zlabel,
                        "root_cause": (
                            f"{zlabel} ECU stopped responding on both 1000BASE-T1 Ethernet and the "
                            "out-of-band CAN side-channel while neighboring power-domain zones stayed healthy."
                        ),
                        "distinguishing_rule": (
                            "CAN=DEAD isolates ECU failure (F4) from Ethernet link failure (F3); "
                            "single-zone impact isolates it from F5 Power Loss."
                        ),
                        "evidence": (
                            f"HB misses={sim.hb_miss[zi]}, CAN={can_state}, "
                            f"Last CPU={cpu:.1f}%, Last Temp={temp:.1f}°C"
                        ),
                        "confidence_pct": 96,
                        "recommended_action": (
                            "Promote hot/warm standbys for Class B dual-wired services (e.g. wheel speed), "
                            "relocate Class A services, and degrade Class C services on CVC."
                        ),
                    }
                )

        elif sim.alive[zi] and sim.link_down[zi]:
            diagnoses.append(
                {
                    "fault_code": "F3-LINK",
                    "category": "Backbone Ethernet Link Isolation",
                    "target": zlabel,
                    "root_cause": (
                        f"{zlabel} missed Ethernet heartbeats ({sim.hb_miss[zi]} misses), BUT the "
                        "out-of-band CAN side-channel confirms the zonal ECU is STILL ALIVE."
                    ),
                    "distinguishing_rule": (
                        "USP Disambiguation: (Ethernet HB=LOST AND CAN=ALIVE) proves a link fault (F3), "
                        "preventing unnecessary failover / duplicate instances."
                    ),
                    "evidence": f"HB misses={sim.hb_miss[zi]}, CAN=ALIVE, LinkDown=True",
                    "confidence_pct": 99,
                    "recommended_action": (
                        "Hold migration (no false failover); command local autonomous fallback on the zone."
                    ),
                }
            )

        elif sim.alive[zi] and (sim.f3[zi] or rtt > dp["rtt_thr_ms"] or loss > dp["loss_thr"]):
            sub = "Latency/Jitter Spike" if rtt > dp["rtt_thr_ms"] else "Packet Loss Burst"
            diagnoses.append(
                {
                    "fault_code": "F3-NET",
                    "category": f"Network Degradation ({sub})",
                    "target": zlabel,
                    "root_cause": (
                        f"Backbone link to {zlabel} exhibits abnormal {sub.lower()} "
                        f"(RTT={rtt:.2f} ms, Loss={loss_pct:.1f}%), threatening control-loop deadlines."
                    ),
                    "distinguishing_rule": (
                        "Elevated RTT/Loss with healthy CPU/Memory and intact heartbeat isolates F3 Network "
                        "degradation from F2 Compute Overload."
                    ),
                    "evidence": f"RTT={rtt:.2f}ms (thr {dp['rtt_thr_ms']}), Loss={loss_pct:.1f}%, DMR={mean_dmr:.1f}%",
                    "confidence_pct": 94,
                    "recommended_action": "Enable local zone fallback for time-critical loops until link clears.",
                }
            )

        if sim.alive[zi] and (sim.f2[zi] or cpu >= dp["cpu_shed_pct"] or mem >= dp["mem_shed_pct"]):
            if mem >= dp["mem_shed_pct"] and cpu < dp["cpu_shed_pct"]:
                code, cat = "F2-MEM", "Memory Pressure / OOM Risk"
                cause = f"{zlabel} memory demand reached {mem:.1f}% (shed threshold {dp['mem_shed_pct']}%), risking OOM kill."
            else:
                code, cat = "F2-CPU", "Compute / CPU Saturation"
                cause = f"{zlabel} CPU reached {cpu:.1f}% (shed threshold {dp['cpu_shed_pct']}%), inflating task response times."
            diagnoses.append(
                {
                    "fault_code": code,
                    "category": cat,
                    "target": zlabel,
                    "root_cause": cause,
                    "distinguishing_rule": (
                        "Intact HB + normal RTT/Loss paired with CPU/Memory threshold exceedance isolates "
                        "F2 Resource Overload from F3 Network and F4 Controller faults."
                    ),
                    "evidence": f"CPU={cpu:.1f}%, Mem={mem:.1f}%, Temp={temp:.1f}°C, DMR={mean_dmr:.1f}%",
                    "confidence_pct": 95,
                    "recommended_action": (
                        "Controlled Degradation: shed P3/P4 non-critical services first; if still overloaded, "
                        "evacuate movable Class A/B services to healthy zones."
                    ),
                }
            )

        if sim.alive[zi] and sim.alarm[zi]:
            diagnoses.append(
                {
                    "fault_code": "F4-PRED",
                    "category": "Predictive Thermal / Load Pre-Failure",
                    "target": zlabel,
                    "root_cause": (
                        f"EMA + linear trend predictor detected sustained positive slope on {zlabel} "
                        f"approaching failure horizon (Temp={temp:.1f}°C, CPU={cpu:.1f}%)."
                    ),
                    "distinguishing_rule": (
                        "Sustained upward trend over prediction window W precedes heartbeat timeout, "
                        "enabling zero-downtime proactive migration."
                    ),
                    "evidence": f"Temp={temp:.1f}°C, CPU={cpu:.1f}%, Alarm=ACTIVE",
                    "confidence_pct": 91,
                    "recommended_action": "Proactively migrate Class A/B services off the degrading zone before crash.",
                }
            )

    # 3. Per-service diagnoses (F1 Crash/Hang, F6 Physical I/O Loss)
    for s in sim.S:
        zlabel = ZONE_LABELS.get(sim.zids[s.home], sim.zids[s.home])
        if s.proc in ("CRASHED", "HUNG") and sim.alive[s.home]:
            code = "F1-CRASH" if s.proc == "CRASHED" else "F1-HANG"
            diagnoses.append(
                {
                    "fault_code": code,
                    "category": f"Software Service {s.proc.title()}",
                    "target": f"{s.id} ({zlabel})",
                    "root_cause": (
                        f"Process {s.id} ({s.cfg.priority}) entered {s.proc} state while host ECU "
                        "CPU, memory, and network links remain nominal."
                    ),
                    "distinguishing_rule": (
                        "Healthy host telemetry + isolated process/watchdog failure separates F1 App Fault "
                        "from F2 Overload and F4 ECU Failure."
                    ),
                    "evidence": f"Proc={s.proc}, Priority={s.cfg.priority}, Backup={s.cfg.backup}",
                    "confidence_pct": 97,
                    "recommended_action": (
                        "Promote hot/warm standby or restart service locally within max_downtime_ms."
                    ),
                }
            )
        if s.io_failed:
            diagnoses.append(
                {
                    "fault_code": "F6-IO",
                    "category": "Physical Sensor / I/O Plausibility Loss",
                    "target": f"{s.id} ({zlabel})",
                    "root_cause": (
                        f"Physical sensor/actuator path for {s.id} failed plausibility/timeout checks "
                        "while the host controller remains healthy."
                    ),
                    "distinguishing_rule": (
                        "Host compute & process alive + invalid sensor input isolates F6 Physical I/O Loss; "
                        "software migration cannot repair a broken sensor."
                    ),
                    "evidence": f"io_failed=True, DegradedMode={s.cfg.degraded_mode}",
                    "confidence_pct": 98,
                    "recommended_action": f"Activate safe Controlled Degradation ({s.cfg.degraded_mode}); do NOT migrate.",
                }
            )

    # Build live 8-signal Health Vector table across all 4 zones
    health_vectors = []
    for zi, zid in enumerate(sim.zids):
        cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi])
        hosted = [s for s in sim.S if s.host == zi]
        mean_dmr = sum(s.pmiss for s in hosted) / len(hosted) * 100.0 if hosted else 0.0
        health_vectors.append(
            {
                "Zone": ZONE_LABELS.get(zid, zid),
                "CPU (%)": round(cpu, 1),
                "Mem (%)": round(mem, 1),
                "Temp (°C)": round(temp, 1),
                "RTT (ms)": round(rtt, 2),
                "Loss (%)": round(loss * 100.0, 2),
                "HB Misses": int(sim.hb_miss[zi]),
                "CAN Side-Channel": "ALIVE" if sim.alive[zi] else "DEAD",
                "Deadline Miss (%)": round(mean_dmr, 1),
            }
        )

    return {
        "t_now": round(t_now, 2),
        "diagnoses": diagnoses,
        "health_vectors": health_vectors,
        "false_failovers_avoided": int(
            sum(1 for d in diagnoses if d["fault_code"] == "F3-LINK")
        ),
    }
