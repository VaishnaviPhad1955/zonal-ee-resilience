"""Main Streamlit entrypoint for the Automotive Zonal E/E Fault-Resilience Console."""
from __future__ import annotations

import streamlit as st

from dashboard.alert_panel import emit_cockpit_chime
from dashboard.components import render_reset_confirmation
from dashboard.fault_lab import render_fault_lab
from dashboard.helper_bot import render_helper_bot
from dashboard.overview import render_overview
from dashboard.recovery import render_recovery_management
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
        page_title="Zonal E/E Fault-Resilience Console",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    if "theme_mode" not in st.session_state:
        st.session_state["theme_mode"] = "light"

    apply_theme(get_theme_mode())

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

    if "active_page" not in st.session_state or st.session_state["active_page"] not in PAGES:
        st.session_state["active_page"] = "System Overview"
    if "sidebar_nav_radio" not in st.session_state or st.session_state["sidebar_nav_radio"] not in PAGES:
        st.session_state["sidebar_nav_radio"] = st.session_state["active_page"]
    if st.session_state.pop("_sync_nav", False):
        st.session_state["sidebar_nav_radio"] = st.session_state["active_page"]

    def _on_nav_change() -> None:
        st.session_state["active_page"] = st.session_state["sidebar_nav_radio"]

    def _reset_session() -> None:
        isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
        alert_mgr.reset_active_session_view()
        alert_mgr.record_info_event(0.0, "Simulation Reset", "Telemetry and faults reset to t = 0.0 s (silent INFO).")

    # ---- Clean Engineering Sidebar ----
    with st.sidebar:
        st.markdown("### Zonal E/E Resilience")
        st.caption("Front · Rear · Driver (Controller) · Passenger")

        st.radio(
            "Navigation",
            PAGES,
            key="sidebar_nav_radio",
            on_change=_on_nav_change,
        )
        st.divider()

        with st.expander("Cockpit Alert Settings", expanded=False):
            alerts_on = st.toggle(
                "Enable Cockpit Alerts",
                value=alert_mgr.alerts_enabled,
                key="sb_alerts_enabled",
                help="Sound plays automatically when a new fault is diagnosed. Disabling stops audio only; detection and logging continue.",
            )
            alert_mgr.alerts_enabled = bool(alerts_on)
            vol_pct = st.slider(
                "Alert Volume (%)",
                min_value=0,
                max_value=100,
                value=int(round(alert_mgr.volume * 100)),
                step=5,
                key="sb_alert_vol",
            )
            alert_mgr.volume = vol_pct / 100.0
            if st.button("Unmute Audio" if alert_mgr.muted else "Mute Audio", width="stretch", key="sb_mute_btn"):
                alert_mgr.muted = not alert_mgr.muted
                st.rerun()

        render_helper_bot(isim, alert_mgr)

        st.divider()
        snap = build_architecture_snapshot(isim.sim)
        st.caption(
            f"**Clock:** `{snap['t_now']:.2f} s` · **Status:** `{snap['system_health']}` · "
            f"**Active Alerts:** `{len(alert_mgr.active_incidents)}`"
        )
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
    except Exception as exc:  # noqa: BLE001 - graceful UI error boundary
        st.error(f"An unexpected error occurred while rendering **{page}**: `{exc}`")
        st.info("You can reset the simulation session from the sidebar or return to **System Overview**.")


if __name__ == "__main__":
    main()
