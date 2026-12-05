"""Multi-Signal Root-Cause Fault Diagnosis & Disambiguation Engine (Project USP).

Given the live health vector of each zone:
    H_i(t) = {CPU_i, MEM_i, TEMP_i, RTT_i, LOSS_i, HB_i, CAN_i, DMR_i}
this module determines *why* a zone or service failed, assigns an automotive
Diagnostic Trouble Code (DTC), computes a 6-signal fault fingerprint, compares
Conventional vs. Proposed recovery behavior, and prescribes the exact recovery action.
"""
from __future__ import annotations

from typing import Any

from zonal.sim import Sim

from engine.architecture_view import ZONE_LABELS


def _zone_fingerprint(sim: Sim, zi: int, io_override: float = 0.0) -> dict[str, float]:
    """Compute normalized 0-100 anomaly fingerprint across 6 diagnostic dimensions."""
    cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi])
    alive = sim.alive[zi]
    hb_score = min(100.0, (sim.hb_miss[zi] / max(sim.P["detect"]["central_hb_miss"], 1)) * 100.0)
    if sim.link_down[zi]:
        hb_score = 100.0
    can_score = 0.0 if alive else 100.0
    cpu_score = min(100.0, max(0.0, (cpu - 35.0) / 55.0 * 100.0))
    mem_score = min(100.0, max(0.0, (mem - 35.0) / 55.0 * 100.0))
    temp_score = min(100.0, max(0.0, (temp - 55.0) / 45.0 * 100.0))
    net_score = min(100.0, max((rtt - 1.0) / 19.0 * 100.0, (loss * 100.0) / 10.0 * 100.0))
    if sim.link_down[zi]:
        net_score = 100.0
    if io_override > 0:
        hb_score = max(hb_score, io_override)
    return {
        "CPU Load": round(cpu_score, 1),
        "Mem Pressure": round(mem_score, 1),
        "Thermal": round(temp_score, 1),
        "Network": round(net_score, 1),
        "Eth HB Loss": round(hb_score, 1),
        "CAN Dead": round(can_score, 1),
    }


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
            cpu, mem, temp, _, _ = (float(x) for x in sim.meas[zi0])
            diagnoses.append(
                {
                    "fault_code": "F5-POWER",
                    "dtc_code": "DTC-P0562",
                    "severity_level": "FAILED",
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
                    "conventional_behavior": (
                        "Attempts blind fixed-partner failover even if partner zone shares the dead power domain."
                    ),
                    "proposed_usp_behavior": (
                        "Detects multi-zone PD outage; moves only Class A/B services to surviving power domain "
                        "& degrades Class C on CVC."
                    ),
                    "evidence": (
                        f"HB misses={sim.hb_miss[zi0]}, CAN=DEAD, Affected Zones={len(zlist)}, "
                        f"Last CPU={cpu:.1f}%, Last Temp={temp:.1f}°C"
                    ),
                    "fingerprint": _zone_fingerprint(sim, zi0),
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
        mean_dmr = sum(s.pmiss for s in hosted) / len(hosted) * 100.0 if hosted else 0.0
        can_state = "ALIVE" if sim.alive[zi] else "DEAD"

        if not sim.alive[zi] and zid not in power_diagnosed_zones:
            if sim.phys[zi]:
                diagnoses.append(
                    {
                        "fault_code": "F6-PHYS",
                        "dtc_code": "DTC-U3000",
                        "severity_level": "FAILED",
                        "category": "Physical Zone / Harness Damage",
                        "target": zlabel,
                        "root_cause": (
                            f"{zlabel} suffered physical hardware/harness loss — local ECU, sensors, "
                            "and dual-wired taps in that physical region are damaged."
                        ),
                        "distinguishing_rule": (
                            "Physical damage signature: Ethernet HB=LOST, CAN=DEAD, and damaged physical "
                            "region flags prevent false recovery claims via migration."
                        ),
                        "conventional_behavior": (
                            "Fails to recognize destroyed sensors/wiring and waits up to 60 s or claims unsafe backup."
                        ),
                        "proposed_usp_behavior": (
                            "Blocks impossible I/O migrations; relocates only Class A software & activates "
                            "safe Controlled Degradation."
                        ),
                        "evidence": f"HB=LOST ({sim.hb_miss[zi]}), CAN={can_state}, PhysDamage=True",
                        "fingerprint": _zone_fingerprint(sim, zi),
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
                        "dtc_code": "DTC-P0600",
                        "severity_level": "FAILED",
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
                        "conventional_behavior": (
                            "Uses fixed partner backup without CPU/I/O feasibility check; single-wired services stall."
                        ),
                        "proposed_usp_behavior": (
                            "Promotes dual-wired P0 wheel standby via I/O check & transitions single-wired "
                            "services to CVC Degraded Mode in <0.4 s."
                        ),
                        "evidence": (
                            f"HB misses={sim.hb_miss[zi]}, CAN={can_state}, "
                            f"Last CPU={cpu:.1f}%, Last Temp={temp:.1f}°C"
                        ),
                        "fingerprint": _zone_fingerprint(sim, zi),
                        "confidence_pct": 96,
                        "recommended_action": (
                            "Promote hot/warm standbys for Class B dual-wired services, relocate Class A services, "
                            "and degrade Class C services on CVC."
                        ),
                    }
                )

        elif sim.alive[zi] and sim.link_down[zi]:
            diagnoses.append(
                {
                    "fault_code": "F3-LINK",
                    "dtc_code": "DTC-U0100",
                    "severity_level": "CRITICAL",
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
                    "conventional_behavior": (
                        "Sees 3 missed Ethernet heartbeats -> FALSELY declares ECU dead & triggers duplicate failover."
                    ),
                    "proposed_usp_behavior": (
                        "Checks CAN=ALIVE -> proves ECU is healthy, prevents false failover & triggers safe local fallback."
                    ),
                    "evidence": f"HB misses={sim.hb_miss[zi]}, CAN=ALIVE, LinkDown=True",
                    "fingerprint": _zone_fingerprint(sim, zi),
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
                    "dtc_code": "DTC-U0401",
                    "severity_level": "WARNING",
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
                    "conventional_behavior": (
                        "Ignores RTT/loss threshold exceedance -> control loops suffer continuous deadline misses."
                    ),
                    "proposed_usp_behavior": (
                        "Detects sustained RTT/loss exceedance -> switches affected loops to local fallback & restores cleanly."
                    ),
                    "evidence": f"RTT={rtt:.2f}ms (thr {dp['rtt_thr_ms']}), Loss={loss_pct:.1f}%, DMR={mean_dmr:.1f}%",
                    "fingerprint": _zone_fingerprint(sim, zi),
                    "confidence_pct": 94,
                    "recommended_action": "Enable local zone fallback for time-critical loops until link clears.",
                }
            )

        zc = sim.A.zones[zid]
        fail_temp = sim.P["predictor"]["fail_level"]["temp"]
        warn_cpu = dp["cpu_clear_pct"]
        warn_mem = dp["mem_clear_pct"]
        warn_temp = fail_temp - 20.0

        if sim.alive[zi] and (sim.f2[zi] or cpu >= warn_cpu or mem >= warn_mem or temp >= warn_temp):
            is_critical = bool(
                sim.f2[zi]
                or cpu >= zc.cpu_limit_pct
                or mem >= zc.mem_limit_pct
                or temp >= fail_temp - 10.0
            )
            sev_lvl = "CRITICAL" if is_critical else "WARNING"
            if mem >= warn_mem and cpu < warn_cpu:
                code, dtc, cat = "F2-MEM", "DTC-P0606", "Memory Pressure / OOM Risk"
                cause = f"{zlabel} memory demand reached {mem:.1f}% ({'critical' if is_critical else 'warning'} threshold)."
            elif temp >= warn_temp and cpu < warn_cpu and mem < warn_mem:
                code, dtc, cat = "F2-TEMP", "DTC-P0217", "Thermal Threshold Exceedance"
                cause = f"{zlabel} ECU temperature reached {temp:.1f}°C (threshold {warn_temp:.0f}°C)."
            else:
                code, dtc, cat = "F2-CPU", "DTC-P0217", "Compute / CPU Saturation"
                cause = f"{zlabel} CPU reached {cpu:.1f}% ({'critical' if is_critical else 'warning'} threshold)."
            diagnoses.append(
                {
                    "fault_code": code,
                    "dtc_code": dtc,
                    "severity_level": sev_lvl,
                    "category": cat,
                    "target": zlabel,
                    "root_cause": cause,
                    "distinguishing_rule": (
                        "Intact HB + normal RTT/Loss paired with CPU/Memory threshold exceedance isolates "
                        "F2 Resource Overload from F3 Network and F4 Controller faults."
                    ),
                    "conventional_behavior": (
                        "No priority shedding -> critical P0/P1 services face deadline misses or blind OOM kills."
                    ),
                    "proposed_usp_behavior": (
                        "Sheds P3/P4 low-priority services first and evacuates Class A/B tasks if headroom stays critical."
                    ),
                    "evidence": f"CPU={cpu:.1f}%, Mem={mem:.1f}%, Temp={temp:.1f}°C, DMR={mean_dmr:.1f}%",
                    "fingerprint": _zone_fingerprint(sim, zi),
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
                    "dtc_code": "DTC-P0218",
                    "severity_level": "WARNING",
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
                    "conventional_behavior": (
                        "Reacts only AFTER the controller crashes (misses 3 heartbeats)."
                    ),
                    "proposed_usp_behavior": (
                        "Raises early pre-failure warning & proactively migrates movable services before crash."
                    ),
                    "evidence": f"Temp={temp:.1f}°C, CPU={cpu:.1f}%, Alarm=ACTIVE",
                    "fingerprint": _zone_fingerprint(sim, zi),
                    "confidence_pct": 91,
                    "recommended_action": "Proactively migrate Class A/B services off the degrading zone before crash.",
                }
            )

    # 3. Per-service diagnoses (F1 Crash/Hang, F6 Physical I/O Loss)
    down_crit_svcs = [s for s in sim.S if s.proc in ("CRASHED", "HUNG") and sim.alive[s.home] and s.prio <= 1]
    for s in sim.S:
        zlabel = ZONE_LABELS.get(sim.zids[s.home], sim.zids[s.home])
        if s.proc in ("CRASHED", "HUNG") and sim.alive[s.home]:
            code = "F1-CRASH" if s.proc == "CRASHED" else "F1-HANG"
            svc_sev = "FAILED" if len(down_crit_svcs) >= 2 and s.prio <= 1 else ("CRITICAL" if s.prio <= 1 else "WARNING")
            diagnoses.append(
                {
                    "fault_code": code,
                    "dtc_code": "DTC-P1601",
                    "severity_level": svc_sev,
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
                    "conventional_behavior": (
                        "Waits 3 x 100 ms central heartbeat cycles before restarting."
                    ),
                    "proposed_usp_behavior": (
                        "Local health agent & hot-peer watchdog detect exit/hang in 30–50 ms and pick fastest recovery."
                    ),
                    "evidence": f"Proc={s.proc}, Priority={s.cfg.priority}, Backup={s.cfg.backup}",
                    "fingerprint": _zone_fingerprint(sim, s.home),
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
                    "dtc_code": "DTC-C0035",
                    "severity_level": "CRITICAL",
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
                    "conventional_behavior": (
                        "Cannot distinguish lost sensor from healthy state -> leaves faulty/invalid output."
                    ),
                    "proposed_usp_behavior": (
                        "Blocks futile migration & transitions to safe fallback mode ({}) within 0.4 s.".format(
                            s.cfg.degraded_mode
                        )
                    ),
                    "evidence": f"io_failed=True, DegradedMode={s.cfg.degraded_mode}",
                    "fingerprint": _zone_fingerprint(sim, s.home, io_override=85.0),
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
