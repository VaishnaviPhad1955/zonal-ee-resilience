#!/usr/bin/env python3
"""End-to-end integration test for the 4-Zone (Front, Rear, Driver, Passenger) Dashboard & USP."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from dashboard.animated_topology import build_animated_topology_html
from dashboard.results import _generate_markdown_report
from database.db_manager import DBManager
from engine import (
    InteractiveSim,
    build_architecture_snapshot,
    diagnose_root_causes,
    evaluate_feasibility_matrix,
    extract_active_flows,
    extract_protocol_messages,
    inspect_recovery_pipeline,
    pop_new_alert_messages,
    run_experiment_suite,
)

RESULTS: list[bool] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append(bool(ok))
    tag = "PASS" if ok else "FAIL"
    print(f"{tag:5s} {name}" + (f"  [{detail}]" if detail else ""))


def main() -> int:
    # 1. Architecture & 4 Zones (FRONT, REAR, DRIVER, PASSENGER)
    isim = InteractiveSim(strategy="proposed", seed=1000, fault_id="FREE")
    s0 = build_architecture_snapshot(isim.sim)
    zids = {z.id for z in s0["zones"]}
    check(
        "initial snapshot healthy with FRONT, REAR, DRIVER, PASSENGER & 16 services",
        s0["system_health"] == "Healthy"
        and zids == {"FRONT", "REAR", "DRIVER", "PASSENGER"}
        and s0["totals"]["services"] == 16,
    )

    # 2. CPU overload on FRONT -> F2-CPU diagnosis
    isim.inject_fault_now("cpu_overload", "FRONT", severity="High", duration_s=15.0, intensity={"extra_cpu_pct": 70.0, "ramp_s": 1.0})
    isim.step_seconds(2.5)
    s_ovl = build_architecture_snapshot(isim.sim)
    front = next(z for z in s_ovl["zones"] if z.id == "FRONT")
    diag_cpu = diagnose_root_causes(isim.sim)
    check("cpu_overload increases FRONT CPU above 80%", front.cpu_pct > 80.0, f"FRONT CPU={front.cpu_pct}%")
    check("USP diagnoser identifies F2-CPU saturation", any(d["fault_code"] == "F2-CPU" for d in diag_cpu["diagnoses"]))

    # 3. Link down on FRONT -> USP disambiguates F3-LINK (HB lost, CAN alive) vs F4-CTRL
    isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
    isim.inject_fault_now("link_down", "FRONT", severity="High", duration_s=15.0)
    isim.step_seconds(0.5)
    diag_link = diagnose_root_causes(isim.sim)
    check(
        "USP diagnoser distinguishes F3-LINK (CAN alive) from F4-CTRL",
        any(d["fault_code"] == "F3-LINK" for d in diag_link["diagnoses"])
        and not any(d["fault_code"] == "F4-CTRL" for d in diag_link["diagnoses"]),
    )

    # 4. Controller failure on DRIVER -> F4-CTRL diagnosis + Class B wheel_driver dual-wired via PASSENGER
    isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
    isim.inject_fault_now("ctrl_fail", "DRIVER", severity="Critical", duration_s=None)
    isim.step_seconds(1.0)
    s_ctrl = build_architecture_snapshot(isim.sim)
    drv_dead = next(z for z in s_ctrl["zones"] if z.id == "DRIVER")
    check("ctrl_fail takes DRIVER offline (Failed)", drv_dead.status == "Failed" and not drv_dead.alive)

    feas_wheel = evaluate_feasibility_matrix(isim.sim, "wheel_driver")
    pax_wheel = next(r for r in feas_wheel if r["Zone ID"] == "PASSENGER")
    check("wheel_driver (Class B dual-wired) I/O reachable via PASSENGER", pax_wheel["I/O Reachable"] is True)

    feas_lamp = evaluate_feasibility_matrix(isim.sim, "lamp_driver")
    check("lamp_driver (Class C single-wired) has ZERO feasible migration targets when DRIVER is down", all(not r["Feasible"] for r in feas_lamp))

    diag_ctrl = diagnose_root_causes(isim.sim)
    check("USP diagnoser classifies F4-CTRL on DRIVER", any(d["fault_code"] == "F4-CTRL" for d in diag_ctrl["diagnoses"]))
    top_d = diag_ctrl["diagnoses"][0]
    check(
        "DTC code, 6-signal fingerprint & Conventional-vs-Proposed diff populated",
        top_d["dtc_code"].startswith("DTC-")
        and len(top_d["fingerprint"]) == 6
        and bool(top_d["conventional_behavior"])
        and bool(top_d["proposed_usp_behavior"]),
    )
    from dashboard.alert_panel import build_fingerprint_figure, synthesize_chime_wav
    fp_fig = build_fingerprint_figure(top_d["fingerprint"], top_d["dtc_code"], top_d["severity_level"])
    wav_bytes = synthesize_chime_wav("CRITICAL")
    check("Fault Fingerprint Plotly chart & WAV chime audio build cleanly", len(fp_fig.data) == 1 and wav_bytes[:4] == b"RIFF")

    rep = inspect_recovery_pipeline(isim.sim)
    check("recovery inspector classifies F4 fault and activates controlled degradation", any(f["code"] == "F4" for f in rep["fault_findings"]))

    # 5. Power domain PD1 outage -> F5-POWER diagnosis (FRONT + DRIVER down together)
    isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
    isim.inject_fault_now("power_int", "FRONT", severity="Critical", duration_s=15.0)
    isim.step_seconds(0.5)
    diag_pwr = diagnose_root_causes(isim.sim)
    check("USP diagnoser identifies correlated F5-POWER outage on PD1", any(d["fault_code"] == "F5-POWER" for d in diag_pwr["diagnoses"]))

    # 6. Message bus & Animated SVG topology (Dark & Light modes)
    flows = extract_active_flows(isim.sim)
    msgs = extract_protocol_messages(isim.sim, limit=10)
    alerts = pop_new_alert_messages(isim)
    svg_dark = build_animated_topology_html(s_ctrl, flows, mode="dark")
    svg_light = build_animated_topology_html(s_ctrl, flows, mode="light")
    check("message bus extracts fault/recovery flows and protocol messages", len(flows) >= 4 and len(msgs) >= 1 and len(alerts) >= 1)
    check("animated SVG topology renders cleanly in Dark and Light modes", "<svg" in svg_dark and "<svg" in svg_light and "animateMotion" in svg_dark)

    # 7. Experiment suite + SQLite + Markdown Report
    with tempfile.TemporaryDirectory() as tmpdir:
        db = DBManager(Path(tmpdir) / "test.db")
        db.log_fault_event(1.0, "DRIVER", "Controller Failure", "Critical", None, {}, "proposed", "test")
        check("SQLite logs and retrieves fault event", len(db.get_fault_events()) == 1)

        cfg = {
            "name": "Driver CTRL-FAIL Paired Suite",
            "n_zones": 4,
            "n_services": 16,
            "fault_id": "CTRL-FAIL",
            "fault_target": "DRIVER",
            "fault_severity": "Medium",
            "duration_s": 40.0,
            "repetitions": 2,
            "seed_start": 100,
            "strategies": ["none", "conventional", "proposed"],
        }
        exp_id = db.save_experiment_config(cfg)
        records, traces = run_experiment_suite(cfg)
        db.save_experiment_runs(exp_id, records)
        runs_df = db.get_experiment_runs(exp_id)
        check("paired experiment suite saves 6 runs (3 strategies x 2 seeds)", len(runs_df) == 6)
        check("sample traces generated for all 3 strategies", set(traces.keys()) == {"none", "conventional", "proposed"})
        prop_cont = runs_df[runs_df["strategy"] == "proposed"]["continuity_pct"].mean()
        none_cont = runs_df[runs_df["strategy"] == "none"]["continuity_pct"].mean()
        check("proposed strategy improves continuity over none on DRIVER CTRL-FAIL", prop_cont > none_cont, f"proposed={prop_cont:.1f}% vs none={none_cont:.1f}%")

        exps_df = db.list_experiments()
        runs_df["strategy_label"] = runs_df["strategy"]
        summary_df = runs_df.groupby(["strategy", "strategy_label"], as_index=False)[
            ["recovery_time_s", "downtime_s", "continuity_pct", "recovery_rate_pct", "migrations", "degraded_count", "shed_count"]
        ].mean()
        md_report = _generate_markdown_report(exps_df.iloc[0], runs_df, summary_df)
        check("Phase 4 Markdown report generator produces valid table", "| strategy |" in md_report and "proposed" in md_report)

    # 8. Streamlit AppTest across the M.Tech Platform Modules + Dark/Light Mode
    pages = [
        "System Overview",
        "Zone & Service Telemetry",
        "Fault Injection Lab",
        "Diagnosis & Recovery Engine",
        "Benchmark & Evidence",
    ]
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    check("AppTest initial load (System Overview) succeeds without exception", not at.exception, str(at.exception))

    for p in pages[1:]:
        at.sidebar.radio(key="sidebar_nav_radio").set_value(p).run()
        check(f"AppTest page '{p}' renders without exception", not at.exception, str(at.exception))

    # Exercise Zone & Service Telemetry switch (DRIVER) + step
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Zone & Service Telemetry").run()
    at.selectbox(key="zm_selected_zone").set_value("DRIVER").run()
    at.button(key="zm_step_5").click().run()
    check("AppTest Zone switch (DRIVER) + step works", not at.exception, str(at.exception))

    # Exercise Fault Lab injection + Pause
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Fault Injection Lab").run()
    at.button(key="fl_inject_btn").click().run()
    check("AppTest Fault Lab 'Inject Fault' button executes cleanly", not at.exception, str(at.exception))
    at.button(key="fl_pause").click().run()
    check("AppTest Fault Lab 'Pause Simulation' executes cleanly", not at.exception, str(at.exception))

    # Exercise Diagnosis & Recovery Engine cycle
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Diagnosis & Recovery Engine").run()
    at.button(key="rec_run_05").click().run()
    check("AppTest Diagnosis & Recovery 'Run Recovery Cycle' executes cleanly", not at.exception, str(at.exception))

    # Exercise Benchmark & Evidence Config -> Results jump & Light/Dark mode toggle
    with tempfile.TemporaryDirectory() as tmpdir:
        db2 = DBManager(Path(tmpdir) / "e2e_ui.db")
        cfg2 = {
            "name": "UI E2E Test",
            "n_zones": 4,
            "n_services": 16,
            "fault_id": "CPU-OVL",
            "fault_target": "FRONT",
            "fault_severity": "Medium",
            "duration_s": 35.0,
            "repetitions": 1,
            "seed_start": 1000,
            "strategies": ["none", "conventional", "proposed"],
        }
        eid2 = db2.save_experiment_config(cfg2)
        recs2, tr2 = run_experiment_suite(cfg2)
        db2.save_experiment_runs(eid2, recs2)

        at2 = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25)
        at2.session_state["db"] = db2
        at2.session_state["selected_experiment_id"] = eid2
        at2.session_state["last_sample_traces"] = tr2
        at2.session_state["last_sample_exp_id"] = eid2
        at2.run()
        at2.sidebar.radio(key="sidebar_nav_radio").set_value("Benchmark & Evidence").run()
        at2.button(key="exp_goto_results").click().run()
        check(
            "AppTest Benchmark 'Open Performance Results' switches cleanly",
            at2.session_state["bench_active_submode"] == "Performance Results & Evidence" and not at2.exception,
            str(at2.exception),
        )
        at2.sidebar.radio(key="theme_radio").set_value("Dark Mode").run()
        check("AppTest Dark Mode renders Performance Results cleanly", at2.session_state["theme_mode"] == "dark" and not at2.exception, str(at2.exception))
        at2.button(key="hdr_theme_toggle").click().run()
        check("AppTest Header Dark/Light toggle switches back to Light Mode", at2.session_state["theme_mode"] == "light" and not at2.exception, str(at2.exception))
        at2.sidebar.selectbox(key="helper_bot_preset").set_value("What is happening right now in the simulation?").run()
        check("AppTest Project Helper Bot answers live query cleanly", "Live State" in at2.session_state["helper_bot_last_a"] and not at2.exception, str(at2.exception))
        at2.sidebar.button(key="sidebar_test_chime").click().run()
        check("AppTest Sidebar Test Alert Sound executes cleanly", not at2.exception, str(at2.exception))

    failed = sum(1 for r in RESULTS if not r)
    print(f"\n==== {failed} check(s) failed ({len(RESULTS)} total) ====")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
