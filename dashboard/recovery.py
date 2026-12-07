"""Page 5: Recovery Management — 8-Stage Proposed Recovery Pipeline & Feasibility Checker."""
from __future__ import annotations

import html
import pandas as pd
import streamlit as st

from dashboard.alert_panel import render_alert_management_drawer, render_dtc_alert_banner
from dashboard.components import render_metric_card, render_page_header, status_badge_html
from dashboard.theme import get_palette
from engine.architecture_view import build_architecture_snapshot
from engine.fault_diagnoser import diagnose_root_causes
from engine.recovery_inspector import evaluate_feasibility_matrix, inspect_recovery_pipeline
from engine.session_sim import InteractiveSim


def render_recovery_management(isim: InteractiveSim) -> None:
    """Render Page 5: 8-Stage Recovery Framework & Feasibility Verification."""
    snap = build_architecture_snapshot(isim.sim)
    rep = inspect_recovery_pipeline(isim.sim)

    render_page_header(
        title="Root-Cause Fault Diagnosis & Criticality-Aware Recovery Engine",
        subtitle=(
            "Multi-signal fault disambiguation (DTC + 8-signal health vector), 8-stage recovery pipeline, "
            "6-condition feasibility matrix, and controlled degradation."
        ),
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=True,
    )

    # ---- PROJECT USP: Multi-Signal Root-Cause Fault Diagnosis Engine ----
    diag = diagnose_root_causes(isim.sim)
    alert_mgr = st.session_state.get("alert_mgr")
    p = get_palette()
    st.markdown("#### 🧠 Multi-Signal Root-Cause Fault Diagnosis Engine (Project USP)")
    if diag["diagnoses"] or (alert_mgr and alert_mgr.active_incidents):
        render_dtc_alert_banner(diag, alert_mgr=alert_mgr, key_prefix="rec")
    if diag["diagnoses"]:
        for d in diag["diagnoses"]:
            st.markdown(
                f"""
                <div class="ee-zone-card" style="border-left: 4px solid #F59E0B;">
                    <div class="ee-card-header">
                        <span style="font-weight:700;font-size:0.98rem;color:{p['text_primary']};">
                            [{html.escape(d['fault_code'])}] {html.escape(d['category'])} — {html.escape(d['target'])}
                        </span>
                        <span class="ee-badge" style="color:#10B981;background:rgba(16,185,129,0.14);">
                            Confidence: {d['confidence_pct']}%
                        </span>
                    </div>
                    <div style="font-size:0.86rem;color:{p['text_primary']};margin-bottom:4px;">
                        <b>Why It Failed:</b> {html.escape(d['root_cause'])}
                    </div>
                    <div style="font-size:0.82rem;color:{p['accent']};margin-bottom:4px;">
                        <b>Disambiguation Proof:</b> {html.escape(d['distinguishing_rule'])}
                    </div>
                    <div style="font-size:0.79rem;color:{p['text_muted']};margin-bottom:4px;">
                        <b>Evidence Signature:</b> <code>{html.escape(d['evidence'])}</code>
                    </div>
                    <div style="font-size:0.82rem;color:#10B981;font-weight:600;">
                        <b>Prescribed Recovery:</b> {html.escape(d['recommended_action'])}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.success(
            "All 4 zones (Front, Rear, Driver [Controller], Passenger) report nominal 8-signal health vectors — "
            "no active faults diagnosed."
        )

    if alert_mgr is not None:
        render_alert_management_drawer(alert_mgr, key_prefix="rec")

    with st.expander("Live 8-Signal Zone Health Vector H_i(t) = {CPU, MEM, TEMP, RTT, LOSS, HB, CAN, DMR}"):
        st.dataframe(pd.DataFrame(diag["health_vectors"]), width="stretch", hide_index=True)

    st.divider()

    # Action Bar
    a1, a2, a3, a4 = st.columns([1.4, 1.4, 1.4, 2.2])
    with a1:
        if st.button("▶ Run Recovery Cycle (+0.5 s)", width="stretch", type="primary", key="rec_run_05"):
            isim.step_seconds(0.5)
            st.rerun()
    with a2:
        if st.button("Advance +2.0 s", width="stretch", key="rec_run_20"):
            isim.step_seconds(2.0)
            st.rerun()
    with a3:
        if isim.strategy != "proposed" and st.button("Switch to Proposed Strategy", width="stretch", key="rec_switch_prop"):
            isim.reset(strategy="proposed", seed=isim.seed, fault_id="FREE")
            st.rerun()
    with a4:
        st.info(f"**Active Stage:** {rep['current_stage']} (`{rep['strategy']}`)")

    if isim.strategy not in ("proposed", "proposed_pred"):
        st.warning(
            f"Current strategy is **`{isim.strategy}`**. The full 8-stage feasibility-checked pipeline "
            "runs under **`proposed`** or **`proposed_pred`**. You can still inspect feasibility checks below."
        )

    # 8-Stage Pipeline Visual Cards (2 rows of 4 stages)
    st.markdown("#### 8-Stage Recovery Pipeline State")
    stage_colors = {"Completed": "Healthy", "Active": "Warning", "Standby": "Healthy"}
    for row_start in (0, 4):
        cols = st.columns(4)
        for col, stg in zip(cols, rep["stages"][row_start : row_start + 4]):
            badge_key = "Healthy" if stg["status"] == "Completed" else ("Critical" if stg["status"] == "Active" else "Warning")
            border = "#10B981" if stg["status"] == "Completed" else (p["accent"] if stg["status"] == "Active" else p["border"])
            with col:
                st.markdown(
                    f"""
                    <div class="ee-zone-card" style="border-top:3px solid {border};min-height:118px;">
                        <div class="ee-card-header">
                            <span style="font-weight:700;font-size:0.86rem;color:{p['text_primary']};">{html.escape(stg['stage'])}</span>
                            {status_badge_html(badge_key if stg['status'] != 'Standby' else 'Healthy')}
                        </div>
                        <div style="font-size:0.75rem;color:{p['accent']};margin-bottom:4px;">State: <b>{html.escape(stg['status'])}</b></div>
                        <div class="ee-card-desc">{html.escape(stg['description'])}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.caption(f"**Pipeline Summary:** {rep['current_stage_detail']}")

    # Counters KPI Row
    cnt = rep["counters"]
    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_metric_card("Reallocations", str(cnt["migrations"]), "Healthy", "Completed moves", "Software services moved or promoted to healthy zones.")
    with k2:
        render_metric_card("Controlled Sheds", str(cnt["shed"]), "Warning" if cnt["shed"] > 0 else "Healthy", "P3/P4 policy stops", "Low-priority services shed to protect P0/P1 resources.")
    with k3:
        render_metric_card("Degraded Services", str(len(rep["degraded_or_shed"])), "Warning" if rep["degraded_or_shed"] else "Healthy", "Safe fallback active", "Services operating in reduced/degraded mode.")
    with k4:
        render_metric_card("Failed Migrations", str(cnt["failed_migrations"]), "Failed" if cnt["failed_migrations"] > 0 else "Healthy", "Aborted plans", "Plans aborted when target became unavailable.")
    with k5:
        render_metric_card("Resumed Services", str(cnt["resumed"]), "Healthy", "Restored after clear", "Policy-shed services safely restarted once resources cleared.")

    # Fault Classification, Impact & Bare-Minimum Limp-Home Safety Tabs
    t_class, t_feas, t_limp, t_actions, t_logs = st.tabs(
        [
            "Fault Detection & Impact",
            "6-Condition Feasibility & Target Scoring",
            "Limp-Home & Safety Precautions",
            "Reallocation & Degradation Decisions",
            "Supervisor Decision Log",
        ]
    )

    with t_class:
        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown("##### Detected & Classified Faults (F1 – F6)")
            if rep["fault_findings"]:
                st.dataframe(pd.DataFrame(rep["fault_findings"]), width="stretch", hide_index=True)
            else:
                st.success("No active F1–F6 faults detected.")
        with c_right:
            st.markdown("##### Impacted Services (Criticality Ordered)")
            if rep["impacted_services"]:
                st.dataframe(pd.DataFrame(rep["impacted_services"]), width="stretch", hide_index=True)
            else:
                st.success("All 16 services are running nominally on their home zones.")

    with t_feas:
        st.markdown("##### Per-Service Feasibility Check & Criticality-Aware Scoring")
        st.caption(
            "A service is ONLY eligible to migrate to a target zone when ALL 6 conditions pass: "
            "(1) Target Healthy, (2) Sufficient CPU, (3) Sufficient Memory, (4) Physical I/O Reachable, "
            "(5) Dependencies/Capabilities Met, and (6) Deadline/WCET Compatibility Satisfied."
        )
        svc_ids = [s.id for s in isim.sim.S]
        default_idx = 0
        if rep["unrecovered"]:
            first_u = rep["unrecovered"][0]["Service"]
            if first_u in svc_ids:
                default_idx = svc_ids.index(first_u)
        sel_svc = st.selectbox("Select Service to Evaluate Feasibility", svc_ids, index=default_idx, key="rec_feas_svc")
        feas_rows = evaluate_feasibility_matrix(isim.sim, sel_svc)
        feas_df = pd.DataFrame(feas_rows)
        st.dataframe(feas_df, width="stretch", hide_index=True)

        svc_obj = isim.sim.by_id[sel_svc]
        if svc_obj.cfg.recoverability == "C":
            st.warning(
                f"**`{sel_svc}` is Class C (Single-Wired Physical I/O on `{svc_obj.cfg.io_zone}`).** "
                f"If `{svc_obj.cfg.io_zone}` loses power or controller hardware, physical I/O is unreachable from every other zone, "
                f"so migration is blocked and controlled degradation (`{svc_obj.cfg.degraded_mode}`) is used."
            )

    with t_limp:
        st.markdown("##### Bare-Minimum Safety Functionality Shift (Limp-Home Operation)")
        st.caption(
            "When a zone controller fails or suffers physical damage, the vehicle maintains bare-minimum "
            "drivability and safety by shifting functions according to priority and physical I/O reachability."
        )
        shift_rows = []
        for s in sorted(isim.sim.S, key=lambda q: (q.prio, q.id)):
            home_z = isim.sim.zids[s.home]
            host_z = "CVC" if s.host == -1 else isim.sim.zids[s.host]
            if s.prio == 0:
                limp_role = "PRESERVE (Safety-Critical): Dual-wired Class B I/O -> Hot standby failover"
            elif s.prio == 1:
                limp_role = f"LIMP-HOME (Essential): {s.cfg.degraded_mode} via CVC if I/O lost"
            elif s.prio == 2:
                limp_role = f"SAFE FALLBACK: {s.cfg.degraded_mode}"
            else:
                limp_role = f"SHED / TERMINATE ({s.cfg.degraded_mode}) to free CPU & power"
            shift_rows.append(
                {
                    "Service": s.id,
                    "Priority": s.cfg.priority,
                    "Home Zone": home_z,
                    "Current Host": host_z,
                    "I/O Class": s.cfg.recoverability,
                    "Current Mode": s.policy if s.proc == "STOPPED" else s.mode,
                    "Limp-Home Safety Shift": limp_role,
                }
            )
        st.dataframe(pd.DataFrame(shift_rows), width="stretch", hide_index=True)

        st.markdown("##### 5 Required Engineering Precautions When a Zone Is Damaged")
        st.markdown(
            """
            1. **Fail-Silent Hardware Watchdog & Transceiver Cut-Off:** Forces a corrupted zonal ECU silent so it cannot babble or flood Ethernet/CAN buses while a healthy zone takes over.
            2. **Smart e-Fuse & Dual-Rail Power Isolation (`PD1` / `PD2`):** Isolates short circuits or thermal power faults within one domain so surviving zones stay powered.
            3. **Cross-Domain Dual-Wired `P0` Safety Sensors (`Class B`):** Critical wheel-speed / braking inputs (`wheel_front ↔ REAR`, `wheel_driver ↔ PASSENGER`) reach an alternate healthy zone across power domains.
            4. **Priority-Based Non-Critical Load Shedding (`P3` / `P4`):** Cabin comfort (`comfort`), diagnostics (`diag_front`), and infotainment (`infotain`) shed immediately to protect `P0`/`P1` CPU, memory, and battery budget.
            5. **Deterministic Degraded Modes & Speed/Torque Cap (`Class C`):** Single-wired actuators (`lamp_*` → `reduced_lighting`, `door_*` → `manual_lock`) shift to deterministic safe states instead of claiming false recovery.
            """
        )

    with t_actions:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("##### Active / Completed Reallocations")
            if rep["pending_plans"]:
                st.markdown("**Pending Plans:**")
                st.dataframe(pd.DataFrame(rep["pending_plans"]), width="stretch", hide_index=True)
            if rep["reallocated"]:
                st.markdown("**Currently Relocated Services:**")
                st.dataframe(pd.DataFrame(rep["reallocated"]), width="stretch", hide_index=True)
            if not rep["pending_plans"] and not rep["reallocated"]:
                st.info("No active or pending service migrations.")
        with c2:
            st.markdown("##### Controlled Degradation & Policy Shedding")
            if rep["degraded_or_shed"]:
                st.dataframe(pd.DataFrame(rep["degraded_or_shed"]), width="stretch", hide_index=True)
            else:
                st.info("No services are currently in degraded or policy-shed mode.")

    with t_logs:
        if rep["recent_logs"]:
            st.dataframe(pd.DataFrame(rep["recent_logs"], columns=["Time (s)", "Supervisor Decision"]), width="stretch", hide_index=True)
        else:
            st.caption("No supervisor decisions logged yet.")
