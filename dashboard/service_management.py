"""Page 3: Service Management — Software Services, Dependencies, I/O & Migration Rules."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components import render_metric_card, render_page_header
from dashboard.theme import get_palette, style_plotly
from engine.architecture_view import build_architecture_snapshot
from engine.session_sim import InteractiveSim
from zonal import model as zmodel


def render_service_management(isim: InteractiveSim) -> None:
    """Render Page 3: Service Management & Physical vs. Software Eligibility."""
    snap = build_architecture_snapshot(isim.sim)
    render_page_header(
        title="Service Management — Criticality, Dependencies & Migration Eligibility",
        subtitle=(
            "Inspect all automotive software services, I/O wiring constraints, resource footprints, "
            "and why physical sensors/actuators cannot be migrated."
        ),
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=True,
    )

    df = pd.DataFrame(isim.get_service_snapshots())

    # Summary KPIs
    c1, c2, c3, c4 = st.columns(4)
    movable_cnt = int(df["Movable Software"].sum())
    non_movable_cnt = int((~df["Movable Software"]).sum())
    crit_cnt = int(df["Criticality"].isin(["P0", "P1"]).sum())
    io_lost_cnt = int((~df["I/O Reachable"]).sum())

    with c1:
        render_metric_card(
            "Total Services",
            str(len(df)),
            "Healthy",
            "Registered software functions",
            "All services defined across Z1–Z4 in config/services.yaml.",
        )
    with c2:
        render_metric_card(
            "Movable Software (A/B)",
            str(movable_cnt),
            "Healthy",
            "Eligible for zone reallocation",
            "Class A (software-only) and Class B (dual-wired I/O) can migrate safely.",
        )
    with c3:
        render_metric_card(
            "I/O-Pinned (Class C)",
            str(non_movable_cnt),
            "Warning",
            "Single-wired physical I/O",
            "Physical sensors/actuators cannot move; compute degrades if I/O zone fails.",
        )
    with c4:
        render_metric_card(
            "Critical Services (P0/P1)",
            str(crit_cnt),
            "Healthy" if io_lost_cnt == 0 else "Critical",
            f"I/O Unreachable: {io_lost_cnt}",
            "Safety-critical & essential services prioritized during recovery.",
        )

    # Filter bar
    f1, f2, f3 = st.columns(3)
    with f1:
        prio_filter = st.multiselect(
            "Filter by Criticality",
            ["P0", "P1", "P2", "P3", "P4"],
            default=["P0", "P1", "P2", "P3", "P4"],
            key="sm_prio_filter",
        )
    with f2:
        cls_filter = st.multiselect(
            "Filter by Recoverability Class",
            ["A", "B", "C"],
            default=["A", "B", "C"],
            key="sm_cls_filter",
        )
    with f3:
        all_zids = [z.id for z in snap["zones"]]
        zone_filter = st.multiselect(
            "Filter by Home Zone",
            all_zids,
            default=all_zids,
            key="sm_zone_filter",
        )

    filtered = df[
        df["Criticality"].isin(prio_filter)
        & df["Recoverability Class"].isin(cls_filter)
        & df["Home ID"].isin(zone_filter)
    ]

    st.markdown("#### Service Inventory & Migration Eligibility Table")
    display_cols = [
        "Service",
        "Home Zone",
        "Current Zone",
        "Criticality Detail",
        "CPU (%)",
        "Mem (%)",
        "Required I/O",
        "Dependencies (Caps)",
        "Output Status",
        "Migration Eligibility",
        "Backup Type",
        "Degraded Mode",
    ]
    st.dataframe(filtered[display_cols], width="stretch", hide_index=True)

    st.info(
        "**Engineering Rule (Hardware vs. Software Separation):** Only software services can be reallocated across "
        "healthy zones. Physical sensors, actuators, single-wired harnesses, and power domains cannot be migrated or "
        "repaired by software. When a Class C service loses its physical I/O path, the system activates its defined "
        "degraded operating mode instead of claiming false recovery."
    )

    # Tabs for Dependency Matrix & Static Failure Impact Explorer (from zonal.model)
    tab_dep, tab_imp = st.tabs(["Resource Dependency Matrix", "Static Failure-Impact Explorer"])

    with tab_dep:
        st.markdown("##### Service-to-Resource Dependency Matrix (`zonal.model.dependency_matrix`)")
        dep_df = zmodel.dependency_matrix(isim.arch)
        p = get_palette()
        fig = px.imshow(
            dep_df,
            color_continuous_scale=[[0.0, p["plot_panel"]], [1.0, p["accent"]]],
            aspect="auto",
            labels=dict(x="Physical / Compute / Network / Power Resource", y="Service", color="Depends"),
        )
        fig.update_layout(
            height=460,
            margin=dict(l=20, r=20, t=20, b=20),
        )
        st.plotly_chart(style_plotly(fig), width="stretch", config={"displayModeBar": False})

    with tab_imp:
        st.markdown("##### First-Order Static Failure-Impact Analysis (`zonal.model.failure_impact`)")
        sc1, sc2 = st.columns(2)
        with sc1:
            fk = st.selectbox(
                "Fault Class",
                ["controller", "network", "physical", "power", "app"],
                key="sm_static_kind",
            )
        with sc2:
            if fk == "power":
                targets = sorted({z.power_domain for z in isim.arch.zones.values()})
            elif fk == "app":
                targets = list(isim.arch.services.keys())
            else:
                targets = list(isim.arch.zones.keys())
            ft = st.selectbox("Target Entity", targets, key="sm_static_target")

        imp_df = zmodel.failure_impact(isim.arch, fk, ft)
        st.dataframe(imp_df, width="stretch", hide_index=True)
