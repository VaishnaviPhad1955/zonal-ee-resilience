#!/usr/bin/env python3
"""End-to-end integration test for the Zonal E/E Fault-Resilience Dashboard."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest

from database.db_manager import DBManager
from engine import (
    InteractiveSim,
    build_architecture_snapshot,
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
    # 1. InteractiveSim + live fault injection + recovery pipeline checks
    isim = InteractiveSim(strategy="proposed", seed=1000, fault_id="FREE")
    s0 = build_architecture_snapshot(isim.sim)
    check("initial snapshot healthy with 4 zones & 16 services", s0["system_health"] == "Healthy" and len(s0["zones"]) == 4 and s0["totals"]["services"] == 16)

    # Inject CPU overload on FL and advance 2.5 s
    isim.inject_fault_now("cpu_overload", "FL", severity="High", duration_s=15.0, intensity={"extra_cpu_pct": 70.0, "ramp_s": 1.0})
    isim.step_seconds(2.5)
    s_ovl = build_architecture_snapshot(isim.sim)
    fl = next(z for z in s_ovl["zones"] if z.id == "FL")
    check("cpu_overload increases FL CPU above 80%", fl.cpu_pct > 80.0, f"FL CPU={fl.cpu_pct}%")

    # Reset and inject controller failure on FL -> check dual-wired wheel_fl feasible on FR, single-wired lamp_fl NOT feasible anywhere
    isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
    isim.inject_fault_now("ctrl_fail", "FL", severity="Critical", duration_s=None)
    isim.step_seconds(1.0)
    s_ctrl = build_architecture_snapshot(isim.sim)
    fl_dead = next(z for z in s_ctrl["zones"] if z.id == "FL")
    check("ctrl_fail takes FL offline (Failed)", fl_dead.status == "Failed" and not fl_dead.alive)

    feas_wheel = evaluate_feasibility_matrix(isim.sim, "wheel_fl")
    fr_wheel = next(r for r in feas_wheel if r["Zone ID"] == "FR")
    check("wheel_fl (Class B dual-wired) feasible on FR or already promoted", fr_wheel["I/O Reachable"] is True)

    feas_lamp = evaluate_feasibility_matrix(isim.sim, "lamp_fl")
    check("lamp_fl (Class C single-wired) has ZERO feasible migration targets when FL is down", all(not r["Feasible"] for r in feas_lamp))

    rep = inspect_recovery_pipeline(isim.sim)
    check("recovery inspector classifies F4 fault and runs controlled degradation", any(f["code"] == "F4" for f in rep["fault_findings"]))

    # Verify message bus, active flows, and animated SVG topology (Dark & Light)
    from dashboard.animated_topology import build_animated_topology_html
    flows = extract_active_flows(isim.sim)
    msgs = extract_protocol_messages(isim.sim, limit=10)
    alerts = pop_new_alert_messages(isim)
    svg_dark = build_animated_topology_html(s_ctrl, flows, mode="dark")
    svg_light = build_animated_topology_html(s_ctrl, flows, mode="light")
    check("message bus extracts fault/recovery flows and protocol messages", len(flows) >= 4 and len(msgs) >= 1 and len(alerts) >= 1)
    check("animated SVG topology renders cleanly in Dark and Light modes", "<svg" in svg_dark and "<svg" in svg_light and "animateMotion" in svg_dark)

    # 2. Experiment suite + SQLite persistence round-trip
    with tempfile.TemporaryDirectory() as tmpdir:
        db = DBManager(Path(tmpdir) / "test.db")
        db.log_fault_event(1.0, "FL", "Controller Failure", "Critical", None, {}, "proposed", "test")
        check("SQLite logs and retrieves fault event", len(db.get_fault_events()) == 1)

        cfg = {
            "name": "Test Paired Suite",
            "n_zones": 4,
            "n_services": 16,
            "fault_id": "CTRL-FAIL",
            "fault_target": "FL",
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
        check("proposed strategy improves continuity over none on CTRL-FAIL", prop_cont > none_cont, f"proposed={prop_cont:.1f}% vs none={none_cont:.1f}%")

        # Also verify Page 7 report generator works without optional dependencies
        from dashboard.results import _generate_markdown_report
        exps_df = db.list_experiments()
        runs_df["strategy_label"] = runs_df["strategy"]
        summary_df = runs_df.groupby(["strategy", "strategy_label"], as_index=False)[
            ["recovery_time_s", "downtime_s", "continuity_pct", "recovery_rate_pct", "migrations", "degraded_count", "shed_count"]
        ].mean()
        md_report = _generate_markdown_report(exps_df.iloc[0], runs_df, summary_df)
        check("Page 7 Markdown report generator produces valid table", "| strategy |" in md_report and "proposed" in md_report)

    # 3. Streamlit AppTest across all 7 pages
    pages = [
        "System Overview",
        "Zone Monitoring",
        "Service Management",
        "Fault Injection Lab",
        "Recovery Management",
        "Experiment Configuration",
        "Results & Analysis",
    ]
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=25).run()
    check("AppTest initial load (System Overview) succeeds without exception", not at.exception, str(at.exception))

    for p in pages[1:]:
        at.sidebar.radio(key="sidebar_nav_radio").set_value(p).run()
        check(f"AppTest page '{p}' renders without exception", not at.exception, str(at.exception))

    # Exercise Zone Monitoring zone switching and stepping
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Zone Monitoring").run()
    at.selectbox(key="zm_selected_zone").set_value("FR").run()
    at.button(key="zm_step_5").click().run()
    check("AppTest Zone Monitoring zone switch + step works", not at.exception, str(at.exception))

    # Exercise Service Management static impact explorer
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Service Management").run()
    at.selectbox(key="sm_static_kind").set_value("power").run()
    at.selectbox(key="sm_static_target").set_value("PD1").run()
    check("AppTest Service Management static explorer works", not at.exception, str(at.exception))

    # Exercise Fault Lab injection button + Pause/Reset confirmation directly via AppTest
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Fault Injection Lab").run()
    at.button(key="fl_inject_btn").click().run()
    check("AppTest Fault Lab 'Inject Fault' button executes cleanly", not at.exception, str(at.exception))
    at.button(key="fl_pause").click().run()
    check("AppTest Fault Lab 'Pause Simulation' executes cleanly", not at.exception, str(at.exception))

    # Verify Recovery Management renders after fault injection
    at.sidebar.radio(key="sidebar_nav_radio").set_value("Recovery Management").run()
    at.button(key="rec_run_05").click().run()
    check("AppTest Recovery Management 'Run Recovery Cycle' executes cleanly", not at.exception, str(at.exception))

    # Test all 7 requested fault categories in InteractiveSim
    for fkind, fkw in [
        ("cpu_overload", {"extra_cpu_pct": 65.0, "ramp_s": 1.0}),
        ("mem_pressure", {"extra_mem_pct": 60.0, "ramp_s": 1.0}),
        ("net_delay", {"delay_ms": 25.0, "jitter_ms": 5.0}),
        ("net_loss", {"loss": 0.08}),
        ("svc_crash", {}),
        ("svc_hang", {}),
        ("ctrl_fail", {}),
        ("power_int", {}),
    ]:
        isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
        evt = isim.inject_fault_now(fkind, "FL", severity="High", duration_s=15.0, intensity=fkw)
        isim.step_seconds(0.5)
        check(f"InteractiveSim live injection of '{fkind}' succeeds", evt["fault_kind"] == fkind)

    # Verify Page 7 renders cleanly with a saved SQLite experiment + sample traces
    with tempfile.TemporaryDirectory() as tmpdir:
        db2 = DBManager(Path(tmpdir) / "e2e_ui.db")
        cfg2 = {
            "name": "UI E2E Test",
            "n_zones": 4,
            "n_services": 16,
            "fault_id": "CPU-OVL",
            "fault_target": "FL",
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
        at2.sidebar.radio(key="sidebar_nav_radio").set_value("Experiment Configuration").run()
        at2.button(key="exp_goto_results").click().run()
        check("AppTest 'View Results in Results & Analysis' button navigates cleanly", at2.session_state["active_page"] == "Results & Analysis" and not at2.exception, str(at2.exception))
        at2.button(key="nav_home_top").click().run()
        check("AppTest 'System Overview' quick-return button navigates cleanly", at2.session_state["active_page"] == "System Overview" and not at2.exception, str(at2.exception))

        # Switch to Light Mode and verify System Overview + Results & Analysis render cleanly
        at2.sidebar.radio(key="theme_radio").set_value("Light Mode").run()
        check("AppTest Light Mode renders System Overview cleanly", at2.session_state["theme_mode"] == "light" and not at2.exception, str(at2.exception))
        at2.sidebar.radio(key="sidebar_nav_radio").set_value("Results & Analysis").run()
        check("AppTest Light Mode renders Results & Analysis cleanly", not at2.exception, str(at2.exception))
        at2.button(key="hdr_theme_toggle").click().run()
        check("AppTest Header Dark/Light toggle button switches back to Dark Mode", at2.session_state["theme_mode"] == "dark" and not at2.exception, str(at2.exception))

    failed = sum(1 for r in RESULTS if not r)
    print(f"\n==== {failed} check(s) failed ({len(RESULTS)} total) ====")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
