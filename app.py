"""Main Streamlit entrypoint for the Automotive Zonal E/E Fault-Resilience Platform."""
from __future__ import annotations

import streamlit as st

from dashboard.alert_panel import emit_cockpit_chime, synthesize_chime_wav
from dashboard.components import navigate_to, render_reset_confirmation
from dashboard.experiment_config import render_experiment_config
from dashboard.fault_lab import render_fault_lab
from dashboard.helper_bot import render_helper_bot
from dashboard.overview import render_overview
from dashboard.recovery import render_recovery_management
from dashboard.results import render_results_analysis
from dashboard.service_management import render_service_management
from dashboard.theme import apply_theme, get_theme_mode
from dashboard.zone_monitoring import render_zone_monitoring
from database.db_manager import DBManager
from engine.alert_manager import AlertManager
from engine.architecture_view import build_architecture_snapshot
from engine.fault_diagnoser import diagnose_root_causes
from engine.session_sim import InteractiveSim

PAGES = [
    "System Overview",
    "Zone & Service Telemetry",
    "Fault Injection Lab",
    "Diagnosis & Recovery Engine",
    "Benchmark & Evidence",
]


def _get_sim() -> InteractiveSim:
    if "isim" not in st.session_state:
        st.session_state["isim"] = InteractiveSim(strategy="proposed", seed=1000, fault_id="FREE")
    return st.session_state["isim"]


def _get_db() -> DBManager:
    if "db" not in st.session_state:
        st.session_state["db"] = DBManager()
    return st.session_state["db"]


def _get_alert_mgr(db: DBManager) -> AlertManager:
    if "alert_mgr" not in st.session_state:
        st.session_state["alert_mgr"] = AlertManager(db)
    return st.session_state["alert_mgr"]


def main() -> None:
    st.set_page_config(
        page_title="Zonal E/E Fault-Resilience Platform",
        page_icon="🚘",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    if "theme_mode" not in st.session_state:
        st.session_state["theme_mode"] = "light"
    if "theme_radio" not in st.session_state:
        st.session_state["theme_radio"] = "Light Mode" if get_theme_mode() == "light" else "Dark Mode"
    if st.session_state.pop("_sync_theme_radio", False):
        st.session_state["theme_radio"] = "Light Mode" if get_theme_mode() == "light" else "Dark Mode"

    apply_theme(get_theme_mode())

    def _on_theme_change() -> None:
        st.session_state["theme_mode"] = "light" if st.session_state["theme_radio"] == "Light Mode" else "dark"

    isim = _get_sim()
    db = _get_db()
    alert_mgr = _get_alert_mgr(db)

    # Synchronize AlertManager directly with the live diagnosis engine on every run
    diag_report = diagnose_root_causes(isim.sim)
    sync_result = alert_mgr.process_diagnoses(isim.sim, diag_report=diag_report)
    st.session_state["_last_alert_sync"] = sync_result
    sound_req = sync_result.get("sound_request")
    if sound_req is not None:
        emit_cockpit_chime(sound_req["severity"], volume=alert_mgr.volume)

    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "System Overview"
    if "sidebar_nav_radio" not in st.session_state:
        st.session_state["sidebar_nav_radio"] = st.session_state["active_page"]
    if st.session_state.pop("_sync_nav", False):
        st.session_state["sidebar_nav_radio"] = st.session_state["active_page"]

    def _on_nav_change() -> None:
        st.session_state["active_page"] = st.session_state["sidebar_nav_radio"]

    def _reset_session() -> None:
        isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
        alert_mgr.reset_active_session_view()
        alert_mgr.record_info_event(0.0, "Simulation Reset", "Telemetry and faults reset to t = 0.0 s (silent INFO).")

    # ---- Sidebar Navigation, Alert Audio Controls & Helper Bot ----
    with st.sidebar:
        st.markdown("## 🚘 Zonal E/E Resilience")
        st.caption("Front · Rear · Driver (Controller) · Passenger")
        st.radio(
            "Theme Mode",
            ["Light Mode", "Dark Mode"],
            horizontal=True,
            key="theme_radio",
            on_change=_on_theme_change,
        )

        # Cockpit Alert Controls
        alerts_on = st.toggle(
            "🔊 Enable Cockpit Alerts",
            value=alert_mgr.alerts_enabled,
            key="sb_alerts_enabled",
            help="When disabled, fault detection and SQLite logging continue silently.",
        )
        alert_mgr.alerts_enabled = bool(alerts_on)

        ac1, ac2 = st.columns(2)
        with ac1:
            if st.button("Unmute" if alert_mgr.muted else "Mute", width="stretch", key="sb_mute_btn"):
                alert_mgr.muted = not alert_mgr.muted
                st.rerun()
        with ac2:
            if st.button("🔔 Test Sound", width="stretch", key="sidebar_test_chime"):
                wav = synthesize_chime_wav("CRITICAL", volume=max(0.25, alert_mgr.volume))
                if wav:
                    emit_cockpit_chime("CRITICAL", volume=max(0.25, alert_mgr.volume))
                    st.audio(wav, format="audio/wav", autoplay=True)

        vol_pct = st.slider(
            "Alert Volume (%)",
            min_value=0,
            max_value=100,
            value=int(round(alert_mgr.volume * 100)),
            step=5,
            key="sb_alert_vol",
        )
        alert_mgr.volume = vol_pct / 100.0
        st.divider()

        if st.button("🏠 System Overview", width="stretch", key="nav_home_top"):
            navigate_to("System Overview")

        st.radio(
            "Platform Modules",
            PAGES,
            key="sidebar_nav_radio",
            on_change=_on_nav_change,
        )

        st.divider()
        render_helper_bot(isim, alert_mgr)

        st.divider()
        st.markdown("#### Live Telemetry Session")
        snap = build_architecture_snapshot(isim.sim)
        st.write(f"**Clock:** `{snap['t_now']:.2f} s / {isim.sim.n * isim.sim.dt:.0f} s`")
        st.write(f"**Strategy:** `{snap['strategy']}`")
        st.write(f"**System Health:** `{snap['system_health']}`")
        st.write(f"**Active Alerts:** `{len(alert_mgr.active_incidents)}`")

        render_reset_confirmation(
            button_label="Reset Simulation Session",
            confirm_key="sidebar_reset",
            warning_text="Reset clock and telemetry back to t = 0.0 s?",
            on_confirm=_reset_session,
        )

    page = st.session_state["active_page"]
    try:
        if page == "System Overview":
            render_overview(isim)
        elif page == "Zone & Service Telemetry":
            tab_z, tab_s = st.tabs(["Zone Telemetry & Headroom", "Service Criticality, I/O & Dependencies"])
            with tab_z:
                render_zone_monitoring(isim)
            with tab_s:
                render_service_management(isim)
        elif page == "Fault Injection Lab":
            render_fault_lab(isim, db)
        elif page == "Diagnosis & Recovery Engine":
            render_recovery_management(isim)
        elif page == "Benchmark & Evidence":
            sub_opts = ["Paired Experiment Setup", "Performance Results & Evidence"]
            if "bench_active_submode" not in st.session_state:
                st.session_state["bench_active_submode"] = sub_opts[0]
            if "bench_submode_radio" not in st.session_state:
                st.session_state["bench_submode_radio"] = st.session_state["bench_active_submode"]
            if st.session_state.pop("_sync_bench", False):
                st.session_state["bench_submode_radio"] = st.session_state["bench_active_submode"]

            def _on_bench_change() -> None:
                st.session_state["bench_active_submode"] = st.session_state["bench_submode_radio"]

            st.radio(
                "Evaluation Workspace",
                sub_opts,
                horizontal=True,
                key="bench_submode_radio",
                on_change=_on_bench_change,
            )
            if st.session_state["bench_active_submode"] == "Paired Experiment Setup":
                render_experiment_config(isim, db)
            else:
                render_results_analysis(isim, db)
    except Exception as exc:  # noqa: BLE001 - graceful UI error boundary
        st.error(f"An unexpected error occurred while rendering **{page}**: `{exc}`")
        st.info("You can reset the simulation session from the sidebar or return to **System Overview**.")


if __name__ == "__main__":
    main()
