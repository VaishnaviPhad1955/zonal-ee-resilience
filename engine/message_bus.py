"""Real-time zonal protocol message bus and animated flow extractor from ``zonal.sim.Sim``."""
from __future__ import annotations

from typing import Any

from zonal.sim import CVC, Sim


def _classify_log_message(t: float, msg: str, sim: Sim) -> dict[str, Any]:
    """Convert a ``Sim.log`` entry into a structured Zone <-> CVC network message."""
    upper = msg.upper()
    src = "CVC"
    dst = "ALL"
    for zid in sim.zids:
        if f" {zid}" in msg or msg.startswith(f"zone {zid}") or f"_{zid.lower()}" in msg:
            if "DETECT" in upper or "FAULT" in upper or "OOM" in upper:
                src, dst = zid, "CVC"
            else:
                src, dst = "CVC", zid
            break

    if "FAULT" in upper or "OOM" in upper or "FAILED" in upper or "LOST" in upper:
        level = "CRITICAL"
        protocol = "CAN-FD / HB"
        icon = "🚨"
    elif "DETECT" in upper or "DEGRADATION" in upper or "FALLBACK" in upper or "PREDICTION" in upper:
        level = "WARNING"
        protocol = "1000BASE-T1"
        icon = "⚠️"
    elif "PROMOTE" in upper or "RELOCATE" in upper or "FAILBACK" in upper or "COMPLETE" in upper or "REBOOTED" in upper or "RESTORED" in upper:
        level = "RECOVERY"
        protocol = "SUPERVISOR"
        icon = "✅"
    else:
        level = "INFO"
        protocol = "1000BASE-T1"
        icon = "📡"

    return {
        "t_s": round(float(t), 2),
        "src": src,
        "dst": dst,
        "level": level,
        "protocol": protocol,
        "icon": icon,
        "message": msg,
    }


def extract_protocol_messages(sim: Sim, limit: int = 12) -> list[dict[str, Any]]:
    """Return the most recent structured Zone <-> CVC messages from ``sim.log``."""
    recent = sim.log[-limit:]
    return [_classify_log_message(t, m, sim) for t, m in reversed(recent)]


def pop_new_alert_messages(isim) -> list[dict[str, Any]]:
    """Return newly emitted WARNING/CRITICAL/RECOVERY messages since last UI check."""
    last_idx = getattr(isim, "last_seen_log_idx", 0)
    log = isim.sim.log
    if last_idx > len(log):
        last_idx = 0
    new_entries = log[last_idx:]
    isim.last_seen_log_idx = len(log)
    alerts = []
    for t, msg in new_entries:
        parsed = _classify_log_message(t, msg, isim.sim)
        if parsed["level"] in ("CRITICAL", "WARNING", "RECOVERY"):
            alerts.append(parsed)
    return alerts


def extract_active_flows(sim: Sim) -> list[dict[str, Any]]:
    """Extract live animated communication, alert, and service-migration flows."""
    flows: list[dict[str, Any]] = []

    # 1. Zone -> CVC heartbeat / alert streams
    for zi, zid in enumerate(sim.zids):
        if not sim.alive[zi] or sim.link_down[zi]:
            flows.append(
                {
                    "src": zid,
                    "dst": "CVC",
                    "kind": "fault",
                    "label": "LINK/HB LOST",
                }
            )
        elif sim.f2[zi] or sim.f3[zi] or sim.alarm[zi]:
            tag = "PRED ALARM" if sim.alarm[zi] else ("OVERLOAD" if sim.f2[zi] else "NET WARN")
            flows.append(
                {
                    "src": zid,
                    "dst": "CVC",
                    "kind": "warning",
                    "label": tag,
                }
            )
        else:
            flows.append(
                {
                    "src": zid,
                    "dst": "CVC",
                    "kind": "heartbeat",
                    "label": "HB 100ms OK",
                }
            )

    # 2. Active service migrations & relocated / degraded hosting flows
    seen_pairs: set[tuple[str, str, str]] = set()
    for s in sim.S:
        home_id = sim.zids[s.home]
        if s.plan is not None:
            tgt_id = "CVC" if s.plan["target"] == CVC else sim.zids[s.plan["target"]]
            key = (home_id, tgt_id, "migration")
            if key not in seen_pairs and home_id != tgt_id:
                seen_pairs.add(key)
                flows.append(
                    {
                        "src": home_id,
                        "dst": tgt_id,
                        "kind": "migration",
                        "label": f"Move {s.id}",
                    }
                )
        elif s.host != s.home and s.proc == "RUN":
            host_id = "CVC" if s.host == CVC else sim.zids[s.host]
            kind = "degraded" if s.mode == "DEG" or host_id == "CVC" else "relocated"
            key = (home_id, host_id, kind)
            if key not in seen_pairs:
                seen_pairs.add(key)
                flows.append(
                    {
                        "src": home_id,
                        "dst": host_id,
                        "kind": kind,
                        "label": f"{s.id} ({'DEG' if kind == 'degraded' else 'ACTIVE'})",
                    }
                )
    return flows
