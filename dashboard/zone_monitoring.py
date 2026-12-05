"""Page 2: Zone Monitoring — Individual zone telemetry, services, and resource headroom."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from dashboard.components import render_metric_card, render_page_header
from dashboard.theme import get_palette, style_plotly
from engine.architecture_view import STATUS_COLORS, ZONE_LABELS, build_architecture_snapshot
from engine.session_sim import InteractiveSim


def _zone_timeseries_figure(df: pd.DataFrame, zid: str, zone_cfg) -> go.Figure:
    """Plot CPU, Memory, Temperature, and Network Delay/Loss over simulation time."""
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=(
            f"{zid} CPU Utilization (%)",
            f"{zid} Memory Utilization (%)",
            f"{zid} ECU Temperature (°C)",
            f"{zid} Network RTT (ms) & Packet Loss (%)",
        ),
        vertical_spacing=0.18,
        horizontal_spacing=0.10,
    )

    t = df["t_s"]
    fig.add_trace(
        go.Scatter(x=t, y=df[f"{zid}_cpu"], name="CPU %", line=dict(color="#22D3EE", width=2.2)),
        row=1,
        col=1,
    )
    fig.add_hline(y=zone_cfg.cpu_limit_pct, line_dash="dash", line_color="#F97316", row=1, col=1)

    fig.add_trace(
        go.Scatter(x=t, y=df[f"{zid}_mem"], name="Memory %", line=dict(color="#38BDF8", width=2.2)),
        row=1,
        col=2,
    )
    fig.add_hline(y=zone_cfg.mem_limit_pct, line_dash="dash", line_color="#F97316", row=1, col=2)

    fig.add_trace(
        go.Scatter(x=t, y=df[f"{zid}_temp"], name="Temp (°C)", line=dict(color="#F59E0B", width=2.2)),
        row=2,
        col=1,
    )

    fig.add_trace(
        go.Scatter(x=t, y=df[f"{zid}_rtt"], name="RTT (ms)", line=dict(color="#10B981", width=2.2)),
        row=2,
        col=2,
    )
    fig.add_trace(
        go.Scatter(
            x=t,
            y=df[f"{zid}_loss_pct"],
            name="Loss (%)",
            line=dict(color="#EF4444", width=1.8, dash="dot"),
        ),
        row=2,
        col=2,
    )

    fig.update_layout(
        height=470,
        margin=dict(l=20, r=20, t=42, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.06, xanchor="right", x=1),
    )
    fig.update_xaxes(title_text="Time (s)")
    return style_plotly(fig)


def render_zone_monitoring(isim: InteractiveSim) -> None:
    """Render Page 2: Detailed Zone Monitoring."""
    snap = build_architecture_snapshot(isim.sim)
    render_page_header(
        title="Zone Monitoring — Per-Zone Telemetry & Resource Headroom",
        subtitle="Inspect individual zonal ECUs, live resource headroom, heartbeat status, and hosted software services.",
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=True,
    )

    # Simulation-time advancement bar
    c1, c2, c3, c4 = st.columns([1.8, 1.0, 1.0, 1.2])
    zone_options = [z.id for z in snap["zones"]]
    with c1:
        selected_zid = st.selectbox(
            "Select Vehicle Zone to Inspect",
            zone_options,
            format_func=lambda zid: ZONE_LABELS.get(zid, zid),
            key="zm_selected_zone",
        )
    with c2:
        st.write("")
        if st.button("Step +1.0 s", width="stretch", key="zm_step_1"):
            isim.step_seconds(1.0)
            st.rerun()
    with c3:
        st.write("")
        if st.button("Step +5.0 s", width="stretch", key="zm_step_5"):
            isim.step_seconds(5.0)
            st.rerun()
    with c4:
        st.write("")
        if st.button("Step +10.0 s", width="stretch", key="zm_step_10"):
            isim.step_seconds(10.0)
            st.rerun()

    z = next(item for item in snap["zones"] if item.id == selected_zid)
    zc = isim.sim.A.zones[selected_zid]
    cpu_avail = max(0.0, z.cpu_limit_pct - z.cpu_pct)
    mem_avail = max(0.0, z.mem_limit_pct - z.mem_pct)

    # Metric Cards with Name, Value, Status, Meaning, and Explanation
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    with m1:
        cpu_st = "Failed" if not z.alive else ("Critical" if z.cpu_pct >= z.cpu_limit_pct else ("Warning" if z.cpu_pct >= 78 else "Healthy"))
        render_metric_card(
            "CPU Usage",
            f"{z.cpu_pct:.1f}%",
            cpu_st,
            f"Headroom: {cpu_avail:.1f}%",
            f"Current compute load vs. {z.cpu_limit_pct:.0f}% real-time safety limit.",
        )
    with m2:
        mem_st = "Failed" if not z.alive else ("Critical" if z.mem_pct >= z.mem_limit_pct else ("Warning" if z.mem_pct >= 75 else "Healthy"))
        render_metric_card(
            "Memory Usage",
            f"{z.mem_pct:.1f}%",
            mem_st,
            f"Headroom: {mem_avail:.1f}%",
            f"RAM footprint of OS, services, and standbys vs. {z.mem_limit_pct:.0f}% limit.",
        )
    with m3:
        tmp_st = "Failed" if not z.alive else ("Critical" if z.temp_c >= 95 else ("Warning" if z.temp_c >= 85 else "Healthy"))
        render_metric_card(
            "Temperature",
            f"{z.temp_c:.1f} °C",
            tmp_st,
            f"Ambient: {zc.ambient_c:.0f} °C",
            "Thermal state of the zonal controller PCB/SoC.",
        )
    with m4:
        rtt_st = "Failed" if z.link_down or not z.alive else ("Warning" if z.rtt_ms > 5.0 else "Healthy")
        render_metric_card(
            "Network Delay",
            f"{z.rtt_ms:.2f} ms" if not z.link_down else "DOWN",
            rtt_st,
            "Zone <-> CVC RTT",
            "Round-trip latency over the 1000BASE-T1 zonal backbone.",
        )
    with m5:
        loss_st = "Failed" if z.link_down or not z.alive else ("Warning" if z.packet_loss_pct > 2.0 else "Healthy")
        render_metric_card(
            "Packet Loss",
            f"{z.packet_loss_pct:.2f}%",
            loss_st,
            "Ethernet link reliability",
            "Share of dropped frames; >2% triggers network degradation handling.",
        )
    with m6:
        hb_st = "Healthy" if z.heartbeat_ok else ("Critical" if z.alive else "Failed")
        render_metric_card(
            "Heartbeat Status",
            "OK" if z.heartbeat_ok else f"MISSED ({z.hb_misses})",
            hb_st,
            "100 ms supervisor pulse",
            "3 consecutive missed heartbeats mark the zone unreachable.",
        )

    p = get_palette()
    # Resource Availability & Hardware Context Banner
    st.markdown(
        f"""
        <div class="ee-zone-card" style="border-left: 4px solid {STATUS_COLORS.get(z.status, '#38BDF8')};">
            <b>{z.label}</b> · Status: <b>{z.status}</b> ({z.status_reason})<br>
            <span style="color:{p['text_muted']};font-size:0.86rem;">
                Power Domain: <b>{z.power_domain}</b> ·
                Hardware Capabilities: <b>{', '.join(z.capabilities)}</b> ·
                Available CPU Headroom: <b>{cpu_avail:.1f}%</b> ·
                Available Memory Headroom: <b>{mem_avail:.1f}%</b>
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Live Time-Series Charts
    st.markdown(f"#### Simulation-Time Telemetry History — {z.label}")
    hist_df = pd.DataFrame(isim.history)
    if len(hist_df) > 1:
        st.plotly_chart(_zone_timeseries_figure(hist_df, selected_zid, zc), width="stretch", config={"displayModeBar": False})
    else:
        st.info("Telemetry starts at `t = 0.0 s`. Click **Step +1.0 s** or **Step +5.0 s** above to record time-series trends.")

    # Hosted Services vs Home Services Table
    st.markdown(f"#### Services Running in {z.label}")
    all_svcs = pd.DataFrame(isim.get_service_snapshots())
    hosted_df = all_svcs[all_svcs["Host ID"] == selected_zid]
    if hosted_df.empty:
        st.warning(f"No software services are currently running on {z.label} (zone offline or all services evacuated).")
    else:
        cols = [
            "Service",
            "Criticality",
            "Process State",
            "Output Status",
            "CPU (%)",
            "Mem (%)",
            "Miss Prob (%)",
            "I/O Reachable",
            "Migration Eligibility",
            "Pending Plan",
        ]
        st.dataframe(hosted_df[cols], width="stretch", hide_index=True)

    relocated_away = all_svcs[(all_svcs["Home ID"] == selected_zid) & (all_svcs["Host ID"] != selected_zid)]
    if not relocated_away.empty:
        st.markdown(f"#### Home Services of {z.label} Relocated Elsewhere")
        st.dataframe(
            relocated_away[["Service", "Criticality", "Current Zone", "Process State", "Output Status", "Mode"]],
            width="stretch",
            hide_index=True,
        )
