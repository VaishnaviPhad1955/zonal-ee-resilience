"""Build structured snapshots of the 4-zone + Central Supervisor architecture.

Reads live state directly from ``zonal.sim.Sim`` (and ``zonal.config.Arch``) so
every metric, link state, and health status on the dashboard reflects the actual
simulation engine rather than static placeholder values.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from zonal.config import Arch
from zonal.sim import CVC, DEG, FULL, IMP, NONE, POL, Sim

ZONE_LABELS: dict[str, str] = {
    "FRONT": "Front Zone",
    "REAR": "Rear Zone",
    "DRIVER": "Driver Zone (Controller)",
    "PASSENGER": "Passenger Zone",
    "FL": "Z1 - Front Left",
    "FR": "Z2 - Front Right",
    "RL": "Z3 - Rear Left",
    "RR": "Z4 - Rear Right",
}

STATUS_COLORS: dict[str, str] = {
    "Healthy": "#10B981",   # Emerald green
    "Warning": "#F59E0B",   # Amber
    "Critical": "#F97316",  # Deep orange
    "Failed": "#EF4444",    # Red
}


@dataclass(frozen=True)
class ZoneSnapshot:
    id: str
    label: str
    short_name: str
    pos: tuple[float, float]
    power_domain: str
    capabilities: list[str]
    alive: bool
    phys_damaged: bool
    link_down: bool
    heartbeat_ok: bool
    hb_misses: int
    cpu_pct: float
    cpu_limit_pct: float
    mem_pct: float
    mem_limit_pct: float
    temp_c: float
    rtt_ms: float
    packet_loss_pct: float
    active_services: int
    degraded_services: int
    stopped_services: int
    failed_services: int
    total_services: int
    status: str
    status_reason: str


@dataclass(frozen=True)
class LinkSnapshot:
    src: str
    dst: str
    kind: str  # "backbone" | "dual_io"
    status: str  # "Healthy" | "Warning" | "Critical" | "Failed"
    rtt_ms: float
    packet_loss_pct: float
    bandwidth_mbps: float
    label: str


def classify_zone_health(sim: Sim, zi: int) -> tuple[str, str]:
    """Classify a zone into Healthy, Warning, Critical, or Failed from live Sim state."""
    zid = sim.zids[zi]
    zc = sim.A.zones[zid]
    dp = sim.P["detect"]
    fail_temp = sim.P["predictor"]["fail_level"]["temp"]

    if not sim.alive[zi]:
        cause = "Physical damage" if sim.phys[zi] else "Controller offline / power loss"
        return "Failed", cause

    cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi])

    if sim.link_down[zi] or sim.decl_lost[zi]:
        return "Critical", "Backbone link down / heartbeat lost"

    failed_hosted = sum(
        1 for s in sim.S if s.host == zi and s.proc in ("CRASHED", "HUNG", "HOSTDOWN")
    )
    if (
        cpu >= zc.cpu_limit_pct
        or mem >= zc.mem_limit_pct
        or temp >= fail_temp - 10.0
        or sim.f2[zi]
        or failed_hosted > 0
    ):
        reasons = []
        if cpu >= zc.cpu_limit_pct or sim.f2[zi]:
            reasons.append(f"CPU {cpu:.1f}%")
        if mem >= zc.mem_limit_pct:
            reasons.append(f"Mem {mem:.1f}%")
        if temp >= fail_temp - 10.0:
            reasons.append(f"Temp {temp:.1f} C")
        if failed_hosted > 0:
            reasons.append(f"{failed_hosted} service(s) down")
        return "Critical", ", ".join(reasons)

    if (
        sim.alarm[zi]
        or sim.f3[zi]
        or cpu >= dp["cpu_clear_pct"]
        or mem >= dp["mem_clear_pct"]
        or temp >= fail_temp - 20.0
        or rtt > dp["rtt_thr_ms"]
        or loss > dp["loss_thr"]
    ):
        reasons = []
        if sim.alarm[zi]:
            reasons.append("Predictive warning")
        if cpu >= dp["cpu_clear_pct"]:
            reasons.append(f"Elevated CPU {cpu:.1f}%")
        if mem >= dp["mem_clear_pct"]:
            reasons.append(f"Elevated Mem {mem:.1f}%")
        if temp >= fail_temp - 20.0:
            reasons.append(f"Warm {temp:.1f} C")
        if rtt > dp["rtt_thr_ms"] or loss > dp["loss_thr"] or sim.f3[zi]:
            reasons.append("Network degradation")
        return "Warning", ", ".join(reasons)

    return "Healthy", "All telemetry within nominal operating bounds"


def build_architecture_snapshot(sim: Sim) -> dict[str, Any]:
    """Extract zone, supervisor, link, and system-wide telemetry from a Sim instance."""
    A: Arch = sim.A
    t_now = getattr(sim, "t_now", 0.0)
    net_cfg = A.raw["network"]
    bw_mbps = float(net_cfg["link_mbps"])

    zones: list[ZoneSnapshot] = []
    links: list[LinkSnapshot] = []

    total_active = 0
    total_degraded = 0
    total_stopped = 0
    total_failed = 0

    for zi, zid in enumerate(sim.zids):
        zc = A.zones[zid]
        cpu, mem, temp, rtt, loss = (float(x) for x in sim.meas[zi])
        loss_pct = loss * 100.0
        hosted = [s for s in sim.S if s.host == zi]

        active_cnt = 0
        deg_cnt = 0
        stop_cnt = 0
        fail_cnt = 0
        for s in hosted:
            code = sim.out_code(s, t_now)
            if code == FULL:
                active_cnt += 1
            elif code == DEG:
                deg_cnt += 1
            elif code == POL or s.proc == "STOPPED":
                stop_cnt += 1
            elif code in (NONE, IMP) or s.proc in ("CRASHED", "HUNG", "HOSTDOWN"):
                fail_cnt += 1

        # Count home-zone services that are currently down even if failed on host
        status, reason = classify_zone_health(sim, zi)
        hb_ok = bool(sim.alive[zi] and not sim.link_down[zi] and sim.hb_miss[zi] == 0)

        zones.append(
            ZoneSnapshot(
                id=zid,
                label=ZONE_LABELS.get(zid, zid),
                short_name=zc.name,
                pos=(float(zc.pos[0]), float(zc.pos[1])),
                power_domain=zc.power_domain,
                capabilities=list(zc.capabilities),
                alive=bool(sim.alive[zi]),
                phys_damaged=bool(sim.phys[zi]),
                link_down=bool(sim.link_down[zi]),
                heartbeat_ok=hb_ok,
                hb_misses=int(sim.hb_miss[zi]),
                cpu_pct=round(cpu, 1),
                cpu_limit_pct=float(zc.cpu_limit_pct),
                mem_pct=round(mem, 1),
                mem_limit_pct=float(zc.mem_limit_pct),
                temp_c=round(temp, 1),
                rtt_ms=round(rtt, 2),
                packet_loss_pct=round(loss_pct, 2),
                active_services=active_cnt,
                degraded_services=deg_cnt,
                stopped_services=stop_cnt,
                failed_services=fail_cnt,
                total_services=len(hosted),
                status=status,
                status_reason=reason,
            )
        )

        # Link from zone to CVC
        if not sim.alive[zi] or sim.link_down[zi]:
            link_status = "Failed"
        elif sim.f3[zi] or rtt > sim.P["detect"]["rtt_thr_ms"] or loss > sim.P["detect"]["loss_thr"]:
            link_status = "Warning"
        else:
            link_status = "Healthy"

        links.append(
            LinkSnapshot(
                src=zid,
                dst="CVC",
                kind="backbone",
                status=link_status,
                rtt_ms=round(rtt, 2),
                packet_loss_pct=round(loss_pct, 2),
                bandwidth_mbps=bw_mbps,
                label=f"{rtt:.2f} ms" if link_status != "Failed" else "LINK DOWN",
            )
        )

        total_active += active_cnt
        total_degraded += deg_cnt
        total_stopped += stop_cnt
        total_failed += fail_cnt

    # Services hosted on Central Supervisor (CVC) in degraded/fallback mode
    cvc_services = [s for s in sim.S if s.host == CVC]
    for s in cvc_services:
        code = sim.out_code(s, t_now)
        if code == FULL:
            total_active += 1
        elif code == DEG:
            total_degraded += 1
        elif code == POL:
            total_stopped += 1
        else:
            total_failed += 1

    # Dual-wired physical I/O cross-links derived from service manifest
    dual_pairs: set[tuple[str, str]] = set()
    for s in A.services.values():
        if s.io_zone and s.io_alt_zone:
            pair = tuple(sorted((s.io_zone, s.io_alt_zone)))
            dual_pairs.add((pair[0], pair[1]))

    zone_by_id = {z.id: z for z in zones}
    for za, zb in sorted(dual_pairs):
        both_alive = zone_by_id[za].alive and zone_by_id[zb].alive
        any_phys = zone_by_id[za].phys_damaged or zone_by_id[zb].phys_damaged
        io_status = "Healthy" if (both_alive and not any_phys) else ("Warning" if (zone_by_id[za].alive or zone_by_id[zb].alive) and not any_phys else "Failed")
        links.append(
            LinkSnapshot(
                src=za,
                dst=zb,
                kind="dual_io",
                status=io_status,
                rtt_ms=0.0,
                packet_loss_pct=0.0,
                bandwidth_mbps=0.0,
                label="Dual-Wired I/O",
            )
        )

    # System-wide health status
    statuses = [z.status for z in zones]
    if "Failed" in statuses or total_failed > 0:
        if any(s.cfg.priority == "P0" and sim.out_code(s, t_now) == NONE for s in sim.S):
            sys_status = "Failed"
        else:
            sys_status = "Critical"
    elif "Critical" in statuses or total_degraded > 0:
        sys_status = "Critical"
    elif "Warning" in statuses or total_stopped > 0:
        sys_status = "Warning"
    else:
        sys_status = "Healthy"

    central_cfg = A.raw["central"]
    supervisor = {
        "id": central_cfg["name"],
        "label": "Central Supervisor (CVC)",
        "cpu_limit_pct": float(central_cfg["cpu_limit_pct"]),
        "mem_limit_pct": float(central_cfg["mem_limit_pct"]),
        "hosted_services": [s.id for s in cvc_services],
        "hosted_count": len(cvc_services),
        "status": "Healthy",
    }

    return {
        "t_now": round(float(t_now), 2),
        "strategy": sim.strat,
        "seed": sim.seed,
        "zones": zones,
        "links": links,
        "supervisor": supervisor,
        "system_health": sys_status,
        "totals": {
            "services": len(sim.S),
            "active": total_active,
            "degraded": total_degraded,
            "stopped": total_stopped,
            "failed": total_failed,
            "mean_cpu_pct": round(sum(z.cpu_pct for z in zones) / len(zones), 1),
            "mean_mem_pct": round(sum(z.mem_pct for z in zones) / len(zones), 1),
            "peak_temp_c": round(max(z.temp_c for z in zones), 1),
            "max_rtt_ms": round(max(z.rtt_ms for z in zones), 2),
            "max_loss_pct": round(max(z.packet_loss_pct for z in zones), 2),
        },
    }
