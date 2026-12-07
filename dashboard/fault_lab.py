"""Page 4: Fault Injection Laboratory — Live fault injection, simulation playback & event log."""
from __future__ import annotations

import time
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.alert_panel import render_alert_management_drawer, render_dtc_alert_banner
from dashboard.components import (
    render_metric_card,
    render_page_header,
    render_reset_confirmation,
)
from dashboard.theme import style_plotly
from database.db_manager import DBManager
from engine.architecture_view import ZONE_LABELS, build_architecture_snapshot
from engine.fault_diagnoser import diagnose_root_causes
from engine.message_bus import pop_new_alert_messages
from engine.session_sim import InteractiveSim

FAULT_CATEGORIES = {
    "CPU Overload": "cpu_overload",
    "Memory Pressure": "mem_pressure",
    "Network Delay": "net_delay",
    "Packet Loss": "net_loss",
    "Service Crash": "svc_crash",
    "Service Hang": "svc_hang",
    "Controller Failure": "ctrl_fail",
    "Predictive Controller Degradation": "ctrl_fail_pre",
    "Power Interruption": "power_int",
    "Link Down (Backbone Isolation)": "link_down",
    "Physical I/O Loss": "io_loss",
    "Physical Zone Damage": "phys_damage",
}

SEVERITY_DEFAULTS = {
    "Low": {"cpu": 35.0, "mem": 30.0, "delay": 10.0, "loss": 0.03},
    "Medium": {"cpu": 55.0, "mem": 50.0, "delay": 20.0, "loss": 0.05},
    "High": {"cpu": 70.0, "mem": 65.0, "delay": 35.0, "loss": 0.12},
    "Critical": {"cpu": 85.0, "mem": 80.0, "delay": 60.0, "loss": 0.25},
}


def _live_health_chart(history: list[dict]) -> go.Figure:
    """Plot all 4 zones' CPU and active service counts over live simulation time."""
    df = pd.DataFrame(history)
    fig = go.Figure()
    palette = ["#22D3EE", "#38BDF8", "#A78BFA", "#10B981"]
    zcols = [c for c in df.columns if c.endswith("_cpu")]
    for idx, col_name in enumerate(zcols):
        zid = col_name.replace("_cpu", "")
        fig.add_trace(
            go.Scatter(
                x=df["t_s"],
                y=df[col_name],
                mode="lines",
                name=f"{zid} CPU (%)",
                line=dict(color=palette[idx % len(palette)], width=2),
            )
        )
    fig.add_trace(
        go.Scatter(
            x=df["t_s"],
            y=df["active_services"],
            mode="lines",
            name="Active Full Services",
            yaxis="y2",
            line=dict(color="#F59E0B", width=2.2, dash="dash"),
        )
    )
    fig.update_layout(
        height=320,
        margin=dict(l=20, r=20, t=28, b=20),
        xaxis=dict(title="Simulation Time (s)"),
        yaxis=dict(title="CPU Utilization (%)", range=[0, 105]),
        yaxis2=dict(title="Active Services", overlaying="y", side="right", range=[0, 18]),
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="right", x=1),
    )
    return style_plotly(fig)


def render_fault_lab(isim: InteractiveSim, db: DBManager) -> None:
    """Render Page 4: Fault Injection Laboratory."""
    snap = build_architecture_snapshot(isim.sim)
    render_page_header(
        title="Fault Injection Laboratory — Controlled Faults & Live Execution",
        subtitle=(
            "Inject realistic hardware, software, resource, and network faults into the running "
            "simulation engine and record every event in SQLite."
        ),
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=True,
    )

    sync = st.session_state.get("_last_alert_sync")
    if sync:
        for al in sync.get("newly_triggered", [])[:3]:
            st.toast(f"[{al['severity']}] {al['dtc_code']} — {al['affected_zone']} @ t={al['sim_time_s']:.2f}s")

    # 1-Click Fault Scenarios Built From the 4-Zone Model
    st.markdown("#### Quick Fault Scenarios (From Created Model)")
    qs1, qs2, qs3, qs4 = st.columns(4)
    with qs1:
        if st.button("1. Driver CPU Overload (70%)", width="stretch", key="fl_preset_cpu"):
            isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
            if st.session_state.get("alert_mgr"):
                st.session_state["alert_mgr"].reset_active_session_view()
            isim.step_seconds(1.0)
            evt = isim.inject_fault_now("cpu_overload", "DRIVER", severity="High", duration_s=20.0, intensity={"extra_cpu_pct": 70.0, "ramp_s": 1.5})
            isim.step_seconds(1.5)
            db.log_fault_event(evt["sim_time_s"], evt["target"], "CPU Overload", "High", 20.0, evt["intensity"], isim.strategy, "Model Preset: Driver CPU Overload")
            st.rerun()
    with qs2:
        if st.button("2. Driver Failure (Limp-Home)", width="stretch", key="fl_preset_ctrl"):
            isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
            if st.session_state.get("alert_mgr"):
                st.session_state["alert_mgr"].reset_active_session_view()
            isim.step_seconds(1.0)
            evt = isim.inject_fault_now("ctrl_fail", "DRIVER", severity="Critical", duration_s=None)
            isim.step_seconds(1.0)
            db.log_fault_event(evt["sim_time_s"], evt["target"], "Controller Failure", "Critical", None, {}, isim.strategy, "Model Preset: Driver Failure Limp-Home")
            st.rerun()
    with qs3:
        if st.button("3. Front Physical Damage", width="stretch", key="fl_preset_phys"):
            isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
            if st.session_state.get("alert_mgr"):
                st.session_state["alert_mgr"].reset_active_session_view()
            isim.step_seconds(1.0)
            evt = isim.inject_fault_now("phys_damage", "FRONT", severity="Critical", duration_s=None)
            isim.step_seconds(1.0)
            db.log_fault_event(evt["sim_time_s"], evt["target"], "Physical Zone Damage", "Critical", None, {}, isim.strategy, "Model Preset: Front Physical Damage")
            st.rerun()
    with qs4:
        if st.button("4. Front Link Isolation (USP)", width="stretch", key="fl_preset_link"):
            isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
            if st.session_state.get("alert_mgr"):
                st.session_state["alert_mgr"].reset_active_session_view()
            isim.step_seconds(1.0)
            evt = isim.inject_fault_now("link_down", "FRONT", severity="High", duration_s=15.0)
            isim.step_seconds(0.8)
            db.log_fault_event(evt["sim_time_s"], evt["target"], "Link Down (Backbone Isolation)", "High", 15.0, {}, isim.strategy, "Model Preset: Front Link Isolation")
            st.rerun()

    st.divider()

    # Top Playback Controls: Start, Pause, Resume, Step, Reset
    st.markdown("#### Simulation Execution Controls")
    b1, b2, b3, b4, b5, b6 = st.columns([1.1, 1.0, 1.0, 1.0, 1.0, 1.4])
    with b1:
        if st.button("▶ Start Simulation", width="stretch", key="fl_start"):
            isim.running = True
            isim.paused = False
            if st.session_state.get("alert_mgr"):
                st.session_state["alert_mgr"].record_info_event(snap["t_now"], "Simulation Started", "Playback started (silent INFO).")
            isim.step_seconds(1.0)
            st.rerun()
    with b2:
        if st.button("⏸ Pause Simulation", width="stretch", key="fl_pause"):
            isim.paused = True
            isim.running = False
            if st.session_state.get("alert_mgr"):
                st.session_state["alert_mgr"].record_info_event(snap["t_now"], "Simulation Paused", "Playback paused by operator (silent INFO).")
            st.rerun()
    with b3:
        if st.button("⏯ Resume Simulation", width="stretch", key="fl_resume"):
            isim.running = True
            isim.paused = False
            isim.step_seconds(1.0)
            st.rerun()
    with b4:
        if st.button("Step +1.0 s", width="stretch", key="fl_step_1"):
            isim.step_seconds(1.0)
            st.rerun()
    with b5:
        if st.button("Step +5.0 s", width="stretch", key="fl_step_5"):
            isim.step_seconds(5.0)
            st.rerun()
    with b6:
        render_reset_confirmation(
            button_label="↺ Reset Simulation",
            confirm_key="fl_reset",
            warning_text="Reset simulation clock and clear active injected faults?",
            on_confirm=lambda: isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE"),
        )

    # Strategy selector & Playback status
    sc1, sc2 = st.columns([1.8, 2.2])
    with sc1:
        new_strat = st.selectbox(
            "Active Recovery Strategy",
            ["none", "conventional", "proposed", "proposed_pred"],
            index=["none", "conventional", "proposed", "proposed_pred"].index(isim.strategy),
            key="fl_strategy_select",
        )
        if new_strat != isim.strategy:
            isim.reset(strategy=new_strat, seed=isim.seed, fault_id="FREE")
            st.rerun()
    with sc2:
        state_lbl = "RUNNING" if isim.running else ("PAUSED" if isim.paused else "READY (STEP MODE)")
        st.info(
            f"**Playback:** {state_lbl} · **Clock:** `t = {snap['t_now']:.2f} s` · "
            f"**Active:** `{snap['totals']['active']}/{snap['totals']['services']}` · "
            f"**Failed:** `{snap['totals']['failed']}`"
        )

    st.divider()

    # Fault Injection Configuration Panel
    col_cfg, col_live = st.columns([1.35, 1.65])
    with col_cfg:
        st.markdown("#### Fault Injection Panel")
        target_zone = st.selectbox(
            "Target Zone",
            [z.id for z in snap["zones"]],
            format_func=lambda zid: ZONE_LABELS.get(zid, zid),
            key="fl_target_zone",
        )
        cat_label = st.selectbox(
            "Fault Category",
            list(FAULT_CATEGORIES.keys()),
            key="fl_fault_category",
        )
        fault_kind = FAULT_CATEGORIES[cat_label]

        target_service = None
        if fault_kind in ("svc_crash", "svc_hang", "io_loss"):
            zone_svcs = [s.id for s in isim.sim.S if s.home == isim.sim.zi[target_zone]]
            target_service = st.selectbox(
                "Target Service",
                zone_svcs,
                key="fl_target_service",
            )

        severity = st.select_slider(
            "Fault Severity",
            options=["Low", "Medium", "High", "Critical"],
            value="High",
            key="fl_severity",
        )
        defaults = SEVERITY_DEFAULTS[severity]

        persistent_kinds = {"svc_crash", "svc_hang", "ctrl_fail", "ctrl_fail_pre", "io_loss", "phys_damage"}
        if fault_kind in persistent_kinds:
            is_persistent = st.checkbox("Persistent Fault (until reset)", value=True, key="fl_persistent")
            duration_s = None if is_persistent else st.slider("Fault Duration (s)", 5.0, 40.0, 20.0, key="fl_dur")
        else:
            duration_s = st.slider("Fault Duration (s)", 5.0, 45.0, 20.0, step=1.0, key="fl_dur")

        # Fault-specific intensity controls
        intensity: dict = {}
        if fault_kind == "cpu_overload":
            extra_cpu = st.slider("Fault Intensity: Extra CPU Load (%)", 20.0, 95.0, defaults["cpu"], step=5.0, key="fl_int_cpu")
            intensity = {"extra_cpu_pct": float(extra_cpu), "ramp_s": 2.0}
        elif fault_kind == "mem_pressure":
            extra_mem = st.slider("Fault Intensity: Extra Memory Pressure (%)", 20.0, 95.0, defaults["mem"], step=5.0, key="fl_int_mem")
            intensity = {"extra_mem_pct": float(extra_mem), "ramp_s": 2.0}
        elif fault_kind == "net_delay":
            delay_ms = st.slider("Fault Intensity: Added Network Delay (ms)", 5.0, 80.0, defaults["delay"], step=2.5, key="fl_int_dly")
            intensity = {"delay_ms": float(delay_ms), "jitter_ms": round(float(delay_ms) * 0.25, 2)}
        elif fault_kind == "net_loss":
            loss_pct = st.slider("Fault Intensity: Packet Loss (%)", 1.0, 50.0, defaults["loss"] * 100.0, step=1.0, key="fl_int_loss")
            intensity = {"loss": round(float(loss_pct) / 100.0, 3)}
        elif fault_kind == "ctrl_fail_pre":
            ramp_s = st.slider("Thermal/Degradation Ramp Time (s)", 10.0, 35.0, 25.0, step=5.0, key="fl_int_ramp")
            intensity = {"ramp_s": float(ramp_s), "gamma": 1.5}
        else:
            st.caption("Intensity is discrete (binary failure / link isolation / I/O loss).")

        if st.button("⚡ Inject Fault", width="stretch", type="primary", key="fl_inject_btn"):
            evt = isim.inject_fault_now(
                fault_kind=fault_kind,
                target_zone=target_zone,
                severity=severity,
                duration_s=duration_s,
                intensity=intensity,
                target_service=target_service,
            )
            db.log_fault_event(
                sim_time_s=evt["sim_time_s"],
                target=evt["target"],
                fault_category=cat_label,
                severity=severity,
                duration_s=duration_s,
                intensity=intensity,
                strategy=isim.strategy,
                notes=f"Injected {fault_kind} via Fault Lab",
            )
            st.success(f"Injected **{cat_label}** on **{evt['target']}** at `t = {evt['sim_time_s']:.2f} s`.")
            st.rerun()

    with col_live:
        st.markdown("#### Live Fault Impact Telemetry")
        k1, k2, k3 = st.columns(3)
        with k1:
            render_metric_card(
                "Faulted Services",
                str(snap["totals"]["failed"]),
                "Healthy" if snap["totals"]["failed"] == 0 else "Failed",
                "Invalid / lost output",
                "Services currently unable to deliver valid output.",
            )
        with k2:
            render_metric_card(
                "Degraded / Shed",
                str(snap["totals"]["degraded"] + snap["totals"]["stopped"]),
                "Healthy" if (snap["totals"]["degraded"] + snap["totals"]["stopped"]) == 0 else "Warning",
                "Controlled degradation active",
                "Services intentionally degraded or policy-shed to protect P0/P1.",
            )
        with k3:
            render_metric_card(
                "Migrations",
                str(isim.sim.cnt["migrations"]),
                "Healthy",
                "Completed reallocations",
                "Software services relocated or promoted to healthy zones.",
            )

        if len(isim.history) > 1:
            st.plotly_chart(_live_health_chart(isim.history), width="stretch", config={"displayModeBar": False})
        else:
            st.info("Start or step the simulation to visualize real-time CPU load and active service trajectories.")

        # Immediate Automotive DTC Alert & Fault Fingerprint USP (driven by diagnosis engine)
        diag = diagnose_root_causes(isim.sim)
        alert_mgr = st.session_state.get("alert_mgr")
        if diag["diagnoses"] or (alert_mgr and alert_mgr.active_incidents):
            render_dtc_alert_banner(diag, alert_mgr=alert_mgr, key_prefix="fl")
        if alert_mgr is not None:
            render_alert_management_drawer(alert_mgr, key_prefix="fl")

    # Recorded Fault Events & Simulator Log
    tab_db, tab_simlog = st.tabs(["Recorded Fault Events (SQLite)", "Simulator Execution Log"])
    with tab_db:
        events_df = db.get_fault_events(limit=50)
        if events_df.empty:
            st.caption("No fault events recorded yet. Click **Inject Fault** above to trigger and log an event.")
        else:
            st.dataframe(
                events_df[["id", "created_at", "sim_time_s", "target", "fault_category", "severity", "duration_s", "strategy"]],
                width="stretch",
                hide_index=True,
            )
            if st.button("Clear Fault Event History", key="fl_clear_events"):
                db.clear_fault_events()
                st.rerun()

    with tab_simlog:
        if not isim.sim.log:
            st.caption("No simulator events logged yet.")
        else:
            log_df = pd.DataFrame(isim.sim.log[-40:][::-1], columns=["Time (s)", "Event / Decision"])
            st.dataframe(log_df, width="stretch", hide_index=True)

    # Auto-advance playback cleanly when running and not paused
    if isim.running and not isim.paused:
        if isim.current_step < isim.sim.n:
            time.sleep(0.25)
            isim.step_seconds(1.0)
            st.rerun()
        else:
            isim.running = False
            st.success("Simulation reached end of horizon.")
