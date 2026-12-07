"""Project-Specific Helper Bot grounded in the Zonal E/E architecture and live simulation."""
from __future__ import annotations

from typing import Any

from engine.architecture_view import build_architecture_snapshot
from engine.fault_diagnoser import diagnose_root_causes
from engine.session_sim import InteractiveSim

PRESET_QUESTIONS: list[str] = [
    "What is happening right now in the simulation?",
    "How does the 4-zone architecture (Front, Rear, Driver, Passenger) work?",
    "What is the project USP (Root-Cause Diagnosis & F3-LINK vs F4-CTRL)?",
    "Why can't single-wired services (lamp_driver, door_front) migrate?",
    "How do the 4 alert severity levels and sound patterns work?",
    "How does duplicate-alert prevention & escalation work?",
    "What are the 8 stages of the Proposed Recovery Pipeline?",
    "What precautions & limp-home shifts keep the car safe if a zone is damaged?",
    "What is Service Continuity and how is it measured?",
]


def answer_project_question(
    question: str,
    isim: InteractiveSim | None = None,
    alert_mgr=None,
) -> str:
    """Return a concise, accurate answer grounded in the project architecture and live state."""
    q = (question or "").strip().lower()
    if not q:
        return "Ask any question about the 4-zone architecture, DTC alerts, recovery pipeline, or live simulation state."

    # 1. Live simulation status inquiry
    if any(k in q for k in ("right now", "current", "live", "happening", "status")):
        if isim is None:
            return "Simulation session is not initialized yet."
        snap = build_architecture_snapshot(isim.sim)
        diag = diagnose_root_causes(isim.sim)
        lines = [
            f"**Live State (`t = {snap['t_now']:.2f} s`, Strategy: `{snap['strategy']}`):**",
            f"- **System Health:** `{snap['system_health']}` | **Active Services:** `{snap['totals']['active']}/{snap['totals']['services']}` | **Failed:** `{snap['totals']['failed']}`",
        ]
        for z in snap["zones"]:
            lines.append(f"- **{z.label}:** `{z.status}` (CPU `{z.cpu_pct:.1f}%`, Mem `{z.mem_pct:.1f}%`, Temp `{z.temp_c:.1f}°C`, RTT `{z.rtt_ms:.2f} ms`)")
        if diag["diagnoses"]:
            lines.append("**Active Diagnoses:**")
            for d in diag["diagnoses"]:
                lines.append(f"- `{d['dtc_code']}` (`{d['severity_level']}`): {d['root_cause']}")
        else:
            lines.append("- **Active Diagnoses:** None (all 4 zones within nominal thresholds).")
        if alert_mgr is not None:
            lines.append(f"- **Active Unresolved Alerts:** `{len(alert_mgr.active_incidents)}`")
        return "\n".join(lines)

    # 2. 4-Zone architecture
    if any(k in q for k in ("4-zone", "four zone", "front", "rear", "driver", "passenger", "topology", "cvc")):
        return (
            "**4-Zone + Central Supervisor (`CVC`) Architecture:**\n"
            "- **`FRONT` (Front Zone, `PD1`)**: `wheel_front` (P0), `lamp_front` (P1), `door_front` (P2), `diag_front` (P4).\n"
            "- **`DRIVER` (Driver Zone — Primary Controller, `PD1`)**: `wheel_driver` (P0), `lamp_driver` (P1), `door_driver` (P2), `temp_mon` (P2).\n"
            "- **`REAR` (Rear Zone, `PD2`)**: `wheel_rear` (P0), `lamp_rear` (P1), `door_rear` (P2), `comfort` (P3).\n"
            "- **`PASSENGER` (Passenger Zone, `PD2`)**: `wheel_passenger` (P0), `lamp_passenger` (P1), `door_passenger` (P2), `infotain` (P4).\n"
            "- **`CVC` (Central Supervisor)**: Monitors `100 ms` Ethernet heartbeats + CAN side-channel, runs root-cause diagnosis, checks target feasibility, and hosts Controlled Degradation fallbacks (so monitoring survives even if `DRIVER` fails)."
        )

    # 3. Project USP / Root-cause diagnosis
    if any(k in q for k in ("usp", "root-cause", "root cause", "f3", "f4", "can", "false failover", "diagnos", "dtc")):
        return (
            "**Project USP — Multi-Signal Root-Cause Fault Diagnosis:**\n"
            "Instead of treating every missed heartbeat as a dead ECU, the diagnoser checks the 8-signal vector "
            "`{CPU, MEM, TEMP, RTT, LOSS, HB, CAN, DMR}`:\n"
            "- **`F3-LINK` (`DTC-U0100`, CRITICAL):** Ethernet heartbeat lost **AND** CAN side-channel `ALIVE` → proves a network link fault, preventing false failover.\n"
            "- **`F4-CTRL` (`DTC-P0600`, FAILED):** Single-zone Ethernet heartbeat lost **AND** CAN `DEAD` → proves ECU failure.\n"
            "- **`F5-POWER` (`DTC-P0562`, FAILED):** Correlated multi-zone dropout on one power domain (`PD1` or `PD2`).\n"
            "- **`F2-CPU/MEM/TEMP` (`DTC-P0217`/`P0606`):** Resource saturation isolated from network/controller faults.\n"
            "- **`F1` (`DTC-P1601`) vs `F6` (`DTC-C0035`/`U3000`):** Separates software crashes from physical sensor/wiring damage."
        )

    # 4. Physical I/O & Class A/B/C rules
    if any(k in q for k in ("single-wired", "class a", "class b", "class c", "lamp", "migrate", "physical", "i/o", "wiring")):
        return (
            "**Hardware vs. Software Migration Rules (`Class A / B / C`):**\n"
            "- **Class A (Software-Only, e.g., `diag_front`, `comfort`, `infotain`):** No physical I/O; movable to any capable healthy zone.\n"
            "- **Class B (Dual-Wired I/O, `wheel_*`):** Wired across independent power domains (`FRONT ↔ REAR`, `DRIVER ↔ PASSENGER`); can migrate and retain sensor access.\n"
            "- **Class C (Single-Wired I/O, e.g., `lamp_driver`, `door_front`):** Physical wiring is pinned to one zone. Software migration cannot restore lost physical sensors/actuators, so the feasibility checker blocks migration and transitions to **Controlled Degradation** on `CVC`."
        )

    # 5. Alert severities & sounds
    if any(k in q for k in ("sound", "beep", "chime", "severity", "alert", "warning", "critical", "failed", "info", "mute", "volume")):
        return (
            "**Severity-Based Cockpit Alert System & Sound Patterns:**\n"
            "- **`INFO` (Silent):** Simulation start/pause, experiment saved, nominal recovery logs → **no sound**.\n"
            "- **`WARNING` (Single Soft Beep):** Elevated CPU (≥78%), high memory (≥75%), thermal warning (≥85°C), RTT > 5 ms, packet loss > 2%, or predictive alarm.\n"
            "- **`CRITICAL` (Double Beep):** CPU/memory limit breach (≥85%), Ethernet link down (`F3-LINK`), P0/P1 service crash/hang, or physical I/O loss.\n"
            "- **`FAILED` (Urgent 4-Pulse Sequence):** Controller failure (`F4-CTRL`), power-domain outage (`F5-POWER`), physical damage (`F6-PHYS`), or multiple P0/P1 services down.\n"
            "- Muting, setting Volume to 0%, or disabling audio stops sound without disabling fault detection or SQLite logging."
        )

    # 6. Duplicate prevention & escalation
    if any(k in q for k in ("duplicate", "repeat", "escalat", "acknowledg", "resolv", "sqlite", "history")):
        return (
            "**Duplicate Prevention, Escalation & Persistence:**\n"
            "- Each active fault is tracked by `(fault_code, affected_zone)` in `AlertManager` and persisted in SQLite (`alert_events`).\n"
            "- Consecutive simulation ticks for the same active fault update recovery status **without replaying the beep**.\n"
            "- If severity escalates (`WARNING → CRITICAL` or `CRITICAL → FAILED`), a new escalated alert and sound pattern fire.\n"
            "- Clicking **Acknowledge** marks the operator aware without falsely marking the fault resolved. Once resolved, if the fault recurs later, it triggers a fresh alert."
        )

    # 7. 8-Stage recovery pipeline
    if any(k in q for k in ("8 stage", "eight stage", "pipeline", "recovery", "feasibility", "degradation", "target")):
        return (
            "**8-Stage Proposed Recovery Pipeline:**\n"
            "1. Health Monitoring (`100 ms` HB + telemetry)\n"
            "2. Fault Detection & Root-Cause Classification (`F1`–`F6`)\n"
            "3. Service Impact Analysis (`P0` → `P4` criticality order)\n"
            "4. 6-Condition Feasibility Check (Zone Healthy, CPU, Memory, I/O Reachable, Capabilities, WCET+RTT ≤ Deadline)\n"
            "5. Criticality-Aware Target Scoring (`health`, `headroom`, `latency`, `utilization`, `migration`)\n"
            "6. Service Reallocation (hot/warm standby promotion or relocation)\n"
            "7. Controlled Degradation (`P3`/`P4` policy shedding or `CVC` degraded mode)\n"
            "8. Recovery Verification & Failback Hold."
        )

    # 8. Service Continuity & Limp-Home safety precautions
    if any(k in q for k in ("continuity", "limp", "precaution", "bare minimum", "safe", "shift", "damage")):
        return (
            "**Service Continuity & Bare-Minimum Safety (Limp-Home) Precautions:**\n"
            "- **Service Continuity** is the percentage of post-fault time that vehicle functions continue delivering valid output (Full or Safe Degraded) without uncontrolled interruption.\n"
            "- When a zone is damaged, 5 key precautions keep the vehicle running safely:\n"
            "  1. **Fail-Silent Isolation:** Hardware watchdog cuts off corrupted outputs so a damaged ECU cannot corrupt Ethernet/CAN.\n"
            "  2. **Smart e-Fuse & Power Domains (`PD1`/`PD2`):** Isolates short circuits to one domain.\n"
            "  3. **Dual-Wired `P0` Safety I/O (`Class B`):** Keeps wheel-speed/braking sensors reachable across power domains.\n"
            "  4. **Load Shedding (`P3/P4`):** Drops comfort & infotainment first to preserve power and CPU.\n"
            "  5. **Controlled Degradation (`Class C`):** Shifts lighting to `reduced_lighting` and doors to `manual_lock` (limp-home) instead of claiming false recovery."
        )

    return (
        "I can answer questions about: **live simulation status**, **4-zone architecture (`Front`, `Rear`, `Driver`, `Passenger`)**, "
        "**Root-Cause USP (`F3-LINK` vs `F4-CTRL`)**, **Class A/B/C I/O migration rules**, **severity-based alert sounds**, "
        "**duplicate prevention/escalation**, **8-stage recovery**, and **paired strategy benchmarking**."
    )
