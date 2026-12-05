"""Intelligent Severity-Based Cockpit Alert Manager.

Connects live fault diagnoses from ``engine.fault_diagnoser`` to SQLite alert
persistence, duplicate-alert suppression, severity escalation, recovery-status
tracking, acknowledgement state, and non-blocking audio pattern selection.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from database.db_manager import DBManager
from engine.fault_diagnoser import diagnose_root_causes
from zonal.sim import CVC, DEG, FULL, NONE, POL, Sim

SEVERITY_RANK: dict[str, int] = {
    "INFO": 0,
    "WARNING": 1,
    "CRITICAL": 2,
    "FAILED": 3,
}

SOUND_PATTERNS: dict[str, str] = {
    "INFO": "none",
    "WARNING": "single_soft_beep",
    "CRITICAL": "double_beep",
    "FAILED": "urgent_repeating",
}


class AlertManager:
    """Stateful alert engine with duplicate suppression, escalation, and SQLite persistence."""

    def __init__(self, db: DBManager) -> None:
        self.db = db
        self.alerts_enabled: bool = True
        self.muted: bool = False
        self.volume: float = 0.75
        # incident_key -> active alert metadata dict
        self.active_incidents: dict[str, dict[str, Any]] = {}
        self.last_sound_request: dict[str, Any] | None = None
        self.recent_info_events: list[dict[str, Any]] = []
        self._load_active_from_db()

    def _load_active_from_db(self) -> None:
        """Restore unresolved active alerts across dashboard restarts without re-beeping."""
        df = self.db.get_alert_events(limit=100)
        if df.empty:
            return
        active_df = df[df["is_active"] == 1]
        for _, row in active_df.iterrows():
            key = f"{row['fault_code']}::{row['affected_zone']}"
            if key not in self.active_incidents:
                self.active_incidents[key] = {
                    "event_id": row["event_id"],
                    "created_at": row["created_at"],
                    "sim_time_s": float(row["sim_time_s"]),
                    "dtc_code": row["dtc_code"],
                    "fault_code": row["fault_code"],
                    "fault_category": row["fault_category"],
                    "severity": row["severity"],
                    "affected_zone": row["affected_zone"],
                    "fault_description": row["fault_description"],
                    "sound_pattern": row["sound_pattern"],
                    "acknowledged": bool(row["acknowledged"]),
                    "resolution_status": row["resolution_status"],
                    "recovery_status": row["recovery_status"],
                    "is_active": True,
                }

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    def _should_play_audio(self, severity: str) -> bool:
        return (
            severity != "INFO"
            and self.alerts_enabled
            and (not self.muted)
            and float(self.volume) > 0.0
        )

    @staticmethod
    def _infer_recovery_status(sim: Sim, diag: dict[str, Any]) -> tuple[str, bool]:
        """Compute realistic recovery status string and whether fault is degraded-contained."""
        t_now = float(getattr(sim, "t_now", 0.0))
        target = diag["target"]
        matched_svcs = []
        for s in sim.S:
            zname = sim.zids[s.home]
            if zname in target or s.id in target or sim.A.zones[zname].power_domain in target:
                matched_svcs.append(s)

        if not matched_svcs:
            return "Monitoring", False

        pending = sum(1 for s in matched_svcs if s.plan is not None)
        full_cnt = sum(1 for s in matched_svcs if sim.out_code(s, t_now) == FULL)
        deg_cnt = sum(1 for s in matched_svcs if sim.out_code(s, t_now) == DEG or s.proc == "STOPPED")
        none_cnt = sum(1 for s in matched_svcs if sim.out_code(s, t_now) == NONE)

        if pending > 0:
            return f"Reallocating ({pending} plan active)", False
        if none_cnt > 0:
            return f"Fault Active ({none_cnt} service(s) down)", False
        if deg_cnt > 0 and full_cnt > 0:
            return f"Controlled Degradation ({full_cnt} full, {deg_cnt} degraded)", True
        if deg_cnt > 0:
            return f"Controlled Degradation ({deg_cnt} degraded)", True
        return "Recovered (Full Output)", False

    def record_info_event(self, sim_time_s: float, title: str, detail: str, zone: str = "SYSTEM") -> dict[str, Any]:
        """Record an informational event silently (never plays sound)."""
        ev = {
            "event_id": f"INF-{uuid.uuid4().hex[:8].upper()}",
            "created_at": self._now_iso(),
            "sim_time_s": round(float(sim_time_s), 2),
            "dtc_code": "INFO",
            "fault_code": "INFO",
            "fault_category": title,
            "severity": "INFO",
            "affected_zone": zone,
            "fault_description": detail,
            "sound_pattern": "none",
            "acknowledged": False,
            "resolution_status": "Informational",
            "recovery_status": "Nominal",
            "is_active": False,
        }
        self.recent_info_events.insert(0, ev)
        self.recent_info_events = self.recent_info_events[:25]
        return ev

    def process_diagnoses(self, sim: Sim, diag_report: dict[str, Any] | None = None) -> dict[str, Any]:
        """Synchronize active alerts with live diagnosis output; emit new/escalated alerts."""
        report = diag_report if diag_report is not None else diagnose_root_causes(sim)
        diagnoses = report.get("diagnoses", [])
        t_now = float(getattr(sim, "t_now", 0.0))

        seen_keys: set[str] = set()
        newly_triggered: list[dict[str, Any]] = []
        sound_to_play: dict[str, Any] | None = None

        for d in diagnoses:
            sev = d.get("severity_level", "WARNING")
            if sev not in SEVERITY_RANK:
                sev = "WARNING"
            key = f"{d['fault_code']}::{d['target']}"
            seen_keys.add(key)
            rec_status, is_deg = self._infer_recovery_status(sim, d)
            res_status = "Degraded" if is_deg else "Active"

            existing = self.active_incidents.get(key)
            if existing is None:
                # Brand-new fault condition detected
                pattern = SOUND_PATTERNS[sev]
                alert = {
                    "event_id": f"ALT-{uuid.uuid4().hex[:8].upper()}",
                    "created_at": self._now_iso(),
                    "sim_time_s": round(t_now, 2),
                    "dtc_code": d["dtc_code"],
                    "fault_code": d["fault_code"],
                    "fault_category": d["category"],
                    "severity": sev,
                    "affected_zone": d["target"],
                    "fault_description": d["root_cause"],
                    "sound_pattern": pattern,
                    "acknowledged": False,
                    "resolution_status": res_status,
                    "recovery_status": rec_status,
                    "is_active": True,
                }
                self.active_incidents[key] = alert
                self.db.insert_alert_event(alert)
                newly_triggered.append(alert)
                if self._should_play_audio(sev):
                    if sound_to_play is None or SEVERITY_RANK[sev] > SEVERITY_RANK[sound_to_play["severity"]]:
                        sound_to_play = {"severity": sev, "pattern": pattern, "event_id": alert["event_id"]}
            else:
                # Check severity escalation (e.g., WARNING -> CRITICAL or CRITICAL -> FAILED)
                if SEVERITY_RANK[sev] > SEVERITY_RANK[existing["severity"]]:
                    self.db.update_alert_resolution(
                        existing["event_id"],
                        resolution_status=f"Escalated to {sev}",
                        recovery_status=rec_status,
                        is_active=False,
                    )
                    pattern = SOUND_PATTERNS[sev]
                    alert = {
                        "event_id": f"ALT-{uuid.uuid4().hex[:8].upper()}",
                        "created_at": self._now_iso(),
                        "sim_time_s": round(t_now, 2),
                        "dtc_code": d["dtc_code"],
                        "fault_code": d["fault_code"],
                        "fault_category": d["category"],
                        "severity": sev,
                        "affected_zone": d["target"],
                        "fault_description": f"[ESCALATED] {d['root_cause']}",
                        "sound_pattern": pattern,
                        "acknowledged": False,
                        "resolution_status": res_status,
                        "recovery_status": rec_status,
                        "is_active": True,
                    }
                    self.active_incidents[key] = alert
                    self.db.insert_alert_event(alert)
                    newly_triggered.append(alert)
                    if self._should_play_audio(sev):
                        if sound_to_play is None or SEVERITY_RANK[sev] > SEVERITY_RANK[sound_to_play["severity"]]:
                            sound_to_play = {"severity": sev, "pattern": pattern, "event_id": alert["event_id"]}
                else:
                    # Same fault on consecutive ticks -> NO repeated sound, update recovery status only
                    if existing["recovery_status"] != rec_status or existing["resolution_status"] != res_status:
                        existing["recovery_status"] = rec_status
                        existing["resolution_status"] = res_status
                        self.db.update_alert_resolution(
                            existing["event_id"],
                            resolution_status=res_status,
                            recovery_status=rec_status,
                            is_active=True,
                        )

        # Resolve any active incident whose underlying diagnosis has genuinely cleared
        cleared_keys = [k for k in list(self.active_incidents.keys()) if k not in seen_keys]
        for key in cleared_keys:
            old = self.active_incidents.pop(key)
            # Check whether services in that target are degraded or fully recovered
            rec_label = "Resolved (Recovered)"
            res_label = "Resolved"
            for s in sim.S:
                zname = sim.zids[s.home]
                if (zname in old["affected_zone"] or s.id in old["affected_zone"]) and (
                    s.mode == "DEG" or s.proc == "STOPPED"
                ):
                    rec_label = "Resolved via Controlled Degradation"
                    break
            self.db.update_alert_resolution(
                old["event_id"],
                resolution_status=res_label,
                recovery_status=rec_label,
                is_active=False,
            )

        self.last_sound_request = sound_to_play
        return {
            "active_alerts": list(self.active_incidents.values()),
            "newly_triggered": newly_triggered,
            "sound_request": sound_to_play,
            "resolved_count": len(cleared_keys),
        }

    def acknowledge(self, event_id: str) -> bool:
        """Acknowledge an alert without marking the underlying fault as resolved."""
        self.db.acknowledge_alert(event_id)
        for alert in self.active_incidents.values():
            if alert["event_id"] == event_id:
                alert["acknowledged"] = True
                return True
        return False

    def acknowledge_all_active(self) -> int:
        """Acknowledge all currently active alerts without clearing faults."""
        cnt = 0
        for alert in self.active_incidents.values():
            if not alert["acknowledged"]:
                self.db.acknowledge_alert(alert["event_id"])
                alert["acknowledged"] = True
                cnt += 1
        return cnt

    def get_history(self, limit: int = 100) -> pd.DataFrame:
        """Return persisted alert history from SQLite."""
        return self.db.get_alert_events(limit=limit)

    def reset_active_session_view(self) -> None:
        """Mark active simulation-session alerts resolved when simulation resets."""
        for key, alert in list(self.active_incidents.items()):
            self.db.update_alert_resolution(
                alert["event_id"],
                resolution_status="Resolved",
                recovery_status="Simulation Reset",
                is_active=False,
            )
            self.active_incidents.pop(key, None)
        self.last_sound_request = None
