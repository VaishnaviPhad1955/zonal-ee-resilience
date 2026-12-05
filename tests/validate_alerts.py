#!/usr/bin/env python3
"""Verification of all 13 Severity-Based Cockpit Alert scenarios and Project Helper Bot."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dashboard.alert_panel import synthesize_chime_wav
from database.db_manager import DBManager
from engine import (
    AlertManager,
    InteractiveSim,
    PRESET_QUESTIONS,
    answer_project_question,
)

RESULTS: list[bool] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append(bool(ok))
    tag = "PASS" if ok else "FAIL"
    print(f"{tag:5s} {name}" + (f"  [{detail}]" if detail else ""))


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        db_path = Path(td) / "alerts_test.db"
        db = DBManager(db_path)
        mgr = AlertManager(db)
        isim = InteractiveSim(strategy="proposed", seed=1000, fault_id="FREE")

        # 1. Informational event: no sound
        info_ev = mgr.record_info_event(0.0, "Simulation Started", "Nominal boot")
        check(
            "1. INFO event produces no sound",
            info_ev["severity"] == "INFO"
            and info_ev["sound_pattern"] == "none"
            and synthesize_chime_wav("INFO", volume=0.8) == b"",
        )

        # 2. Warning event (real CPU warning threshold >=78% & <85%): single soft beep
        isim.inject_fault_now(
            "cpu_overload",
            "FRONT",
            severity="Low",
            duration_s=15.0,
            intensity={"extra_cpu_pct": 43.0, "ramp_s": 0.1},
        )
        isim.step_seconds(0.3)
        r_warn = mgr.process_diagnoses(isim.sim)
        w_snd = r_warn["sound_request"]
        check(
            "2. WARNING event triggers single_soft_beep",
            w_snd is not None and w_snd["severity"] == "WARNING" and w_snd["pattern"] == "single_soft_beep",
            str(w_snd),
        )

        # 5. Same fault on consecutive simulation ticks: NO repeated sound
        isim.step_seconds(0.2)
        r_dup = mgr.process_diagnoses(isim.sim)
        check("5. Consecutive ticks for same active fault play NO repeated sound", r_dup["sound_request"] is None)

        # 6. Warning escalates to Critical (push FRONT CPU above 85% limit)
        isim.inject_fault_now(
            "cpu_overload",
            "FRONT",
            severity="High",
            duration_s=15.0,
            intensity={"extra_cpu_pct": 70.0, "ramp_s": 0.1},
        )
        isim.step_seconds(0.3)
        r_esc_crit = mgr.process_diagnoses(isim.sim)
        ec_snd = r_esc_crit["sound_request"]
        check(
            "6. WARNING escalating to CRITICAL triggers double_beep",
            ec_snd is not None and ec_snd["severity"] == "CRITICAL" and ec_snd["pattern"] == "double_beep",
            str(ec_snd),
        )

        # 3. Critical event standalone (Ethernet link isolation F3-LINK): double beep
        isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
        mgr.reset_active_session_view()
        isim.inject_fault_now("link_down", "FRONT", severity="High", duration_s=2.0)
        isim.step_seconds(0.3)
        r_crit = mgr.process_diagnoses(isim.sim)
        c_snd = r_crit["sound_request"]
        check(
            "3. CRITICAL event (F3-LINK) triggers double_beep",
            c_snd is not None and c_snd["severity"] == "CRITICAL" and c_snd["pattern"] == "double_beep",
            str(c_snd),
        )

        # 8. Fault acknowledged: underlying fault remains active
        crit_eid = r_crit["active_alerts"][0]["event_id"]
        mgr.acknowledge(crit_eid)
        hist_ack = mgr.get_history()
        row_ack = hist_ack[hist_ack["event_id"] == crit_eid].iloc[0]
        check(
            "8. Acknowledged alert stays Active until fault resolves",
            bool(row_ack["acknowledged"]) and int(row_ack["is_active"]) == 1,
        )

        # 9. Fault resolves when link_down expires -> history marks Resolved & re-injection alerts again
        isim.step_seconds(2.5)
        r_res = mgr.process_diagnoses(isim.sim)
        hist_res = mgr.get_history()
        row_res = hist_res[hist_res["event_id"] == crit_eid].iloc[0]
        check(
            "9a. Resolved fault updates alert history to Resolved (is_active=0)",
            row_res["resolution_status"] == "Resolved" and int(row_res["is_active"]) == 0,
        )
        isim.inject_fault_now("link_down", "FRONT", severity="High", duration_s=5.0)
        isim.step_seconds(0.3)
        r_re = mgr.process_diagnoses(isim.sim)
        check(
            "9b. Recurring fault after resolution triggers a new alert & sound",
            r_re["sound_request"] is not None and len(r_re["newly_triggered"]) >= 1,
        )

        # 7. Critical escalates to Failed (1 P0 crash = CRITICAL -> 2nd P0 crash = FAILED)
        isim.reset(strategy="none", seed=1000, fault_id="FREE")
        mgr.reset_active_session_view()
        isim.inject_fault_now("svc_crash", "FRONT", target_service="wheel_front", duration_s=None)
        isim.step_seconds(0.2)
        r_s1 = mgr.process_diagnoses(isim.sim)
        check("7a. Single P0 crash triggers CRITICAL", r_s1["sound_request"]["severity"] == "CRITICAL")
        isim.inject_fault_now("svc_crash", "DRIVER", target_service="wheel_driver", duration_s=None)
        isim.step_seconds(0.2)
        r_s2 = mgr.process_diagnoses(isim.sim)
        check(
            "7b. Second P0 crash escalates to FAILED with urgent_repeating",
            r_s2["sound_request"] is not None
            and r_s2["sound_request"]["severity"] == "FAILED"
            and r_s2["sound_request"]["pattern"] == "urgent_repeating",
            str(r_s2["sound_request"]),
        )

        # 4. Failed event standalone (Controller Failure F4-CTRL): urgent repeating pattern
        isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
        mgr.reset_active_session_view()
        isim.inject_fault_now("ctrl_fail", "DRIVER", severity="Critical", duration_s=None)
        isim.step_seconds(0.4)
        r_fail = mgr.process_diagnoses(isim.sim)
        f_snd = r_fail["sound_request"]
        check(
            "4. FAILED event (F4-CTRL) triggers urgent_repeating pattern",
            f_snd is not None and f_snd["severity"] == "FAILED" and f_snd["pattern"] == "urgent_repeating",
            str(f_snd),
        )

        # 10. Alerts disabled: no sound, detection & SQLite logging continue
        isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
        mgr.reset_active_session_view()
        mgr.alerts_enabled = False
        before_cnt = len(mgr.get_history(limit=500))
        isim.inject_fault_now("ctrl_fail", "REAR", severity="Critical", duration_s=None)
        isim.step_seconds(0.4)
        r_dis = mgr.process_diagnoses(isim.sim)
        after_cnt = len(mgr.get_history(limit=500))
        check(
            "10. Alerts disabled suppresses sound while detection & SQLite logging continue",
            r_dis["sound_request"] is None and after_cnt > before_cnt,
        )

        # 11. Volume set to zero: no audible output
        mgr.alerts_enabled = True
        mgr.volume = 0.0
        check(
            "11. Volume=0 produces empty WAV bytes and suppresses sound",
            synthesize_chime_wav("FAILED", volume=0.0) == b"" and not mgr._should_play_audio("FAILED"),
        )

        # 12. Test Alert Sound generates distinct finite WAV patterns for WARNING/CRITICAL/FAILED
        w_wav = synthesize_chime_wav("WARNING", volume=0.75)
        c_wav = synthesize_chime_wav("CRITICAL", volume=0.75)
        f_wav = synthesize_chime_wav("FAILED", volume=0.75)
        check(
            "12. Test Alert Sound synthesizes distinct finite WAV patterns",
            w_wav[:4] == b"RIFF" and c_wav[:4] == b"RIFF" and f_wav[:4] == b"RIFF"
            and len(w_wav) < len(c_wav) < len(f_wav),
            f"lens={len(w_wav)},{len(c_wav)},{len(f_wav)}",
        )

        # 13. Dashboard restart: SQLite history remains available in new AlertManager
        mgr_restarted = AlertManager(DBManager(db_path))
        persisted = mgr_restarted.get_history(limit=500)
        check(
            "13. Alert history persists across dashboard restarts",
            len(persisted) == after_cnt and len(mgr_restarted.active_incidents) >= 1,
        )

        # 14. Project Helper Bot answers all preset questions + live status cleanly
        ok_bot = True
        for pq in PRESET_QUESTIONS:
            ans = answer_project_question(pq, isim=isim, alert_mgr=mgr_restarted)
            if len(ans) < 30:
                ok_bot = False
        check("14. Project Helper Bot answers all preset & live-state queries", ok_bot)

    failed = sum(1 for r in RESULTS if not r)
    print(f"\n==== {failed} check(s) failed ({len(RESULTS)} total) ====")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
