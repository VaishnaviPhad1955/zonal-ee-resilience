"""Page 1: System Overview — 4-Zone E/E Architecture, Central Supervisor, Performance & Events."""
from __future__ import annotations

import html
import time
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from dashboard.animated_topology import build_animated_topology_html
from dashboard.components import render_metric_card, render_page_header, status_badge_html
from dashboard.theme import get_palette, get_theme_mode, style_plotly
from engine.architecture_view import STATUS_COLORS, build_architecture_snapshot
from engine.message_bus import (
    extract_active_flows,
    extract_protocol_messages,
    pop_new_alert_messages,
)
from engine.session_sim import InteractiveSim


def _build_architecture_figure(snapshot: dict, mode: str | None = None) -> go.Figure:
    """Build an interactive Plotly vehicle zonal architecture diagram (Dark & Light aware)."""
    p = get_palette(mode)
    zones = {z.id: z for z in snapshot["zones"]}
    links = snapshot["links"]
    sup = snapshot["supervisor"]

    # Zone boxes placed on left & right of the central vehicle silhouette
    zone_coords = {
        "FL": (-1.18, 0.78),
        "FR": (1.18, 0.78),
        "RL": (-1.18, -0.78),
        "RR": (1.18, -0.78),
    }
    anchor_coords = {
        "FL": (-0.42, 0.62),
        "FR": (0.42, 0.62),
        "RL": (-0.42, -0.62),
        "RR": (0.42, -0.62),
    }

    fig = go.Figure()

    # 1. Top-down vehicle silhouette in the center
    # Outer chassis body
    fig.add_shape(
        type="rect",
        x0=-0.42,
        y0=-1.02,
        x1=0.42,
        y1=1.02,
        line=dict(color=p["car_stroke"], width=2.4),
        fillcolor=p["car_fill"],
        layer="below",
    )
    # Four wheels
    for wx0, wy0, wx1, wy1 in [
        (-0.48, 0.45, -0.42, 0.80),
        (0.42, 0.45, 0.48, 0.80),
        (-0.48, -0.80, -0.42, -0.45),
        (0.42, -0.80, 0.48, -0.45),
    ]:
        fig.add_shape(
            type="rect",
            x0=wx0,
            y0=wy0,
            x1=wx1,
            y1=wy1,
            line=dict(color=p["text_muted"], width=1),
            fillcolor=p["text_muted"],
            layer="below",
        )
    # Windshield & rear glass
    fig.add_shape(
        type="rect",
        x0=-0.30,
        y0=0.35,
        x1=0.30,
        y1=0.68,
        line=dict(color=p["car_stroke"], width=1.2),
        fillcolor=p["car_glass"],
        layer="below",
    )
    fig.add_shape(
        type="rect",
        x0=-0.28,
        y0=-0.72,
        x1=0.28,
        y1=-0.48,
        line=dict(color=p["car_stroke"], width=1.2),
        fillcolor=p["car_glass"],
        layer="below",
    )
    fig.add_annotation(
        x=0.0,
        y=1.18,
        text="▲ FRONT (1000BASE-T1 Backbone)",
        showarrow=False,
        font=dict(size=10.5, color=p["accent"]),
    )
    fig.add_annotation(
        x=0.0,
        y=-1.18,
        text="REAR AXLE",
        showarrow=False,
        font=dict(size=9.5, color=p["text_muted"]),
    )

    # 2. Backbone links (Zone <-> CVC) and Dual-Wired I/O cross-links
    for lk in links:
        color = STATUS_COLORS.get(lk.status, p["accent"])
        if lk.kind == "backbone":
            zx, zy = zone_coords[lk.src]
            ax, ay = anchor_coords[lk.src]
            cx, cy = (0.0, 0.0)
            dash = "solid" if lk.status != "Failed" else "dot"
            width = 3.0 if lk.status != "Failed" else 2.2
            hover = (
                f"<b>{lk.src} ↔ {lk.dst}</b><br>"
                f"1000BASE-T1 ({lk.bandwidth_mbps:.0f} Mbps)<br>"
                f"Status: {lk.status} | RTT: {lk.rtt_ms:.2f} ms | Loss: {lk.packet_loss_pct:.2f}%"
            )
            fig.add_trace(
                go.Scatter(
                    x=[zx, ax, cx],
                    y=[zy, ay, cy],
                    mode="lines",
                    line=dict(color=color, width=width, dash=dash),
                    hoverinfo="text",
                    text=[hover, hover, hover],
                    showlegend=False,
                )
            )
            fig.add_annotation(
                x=(zx + ax) / 2.0,
                y=(zy + ay) / 2.0 + (0.12 if zy > 0 else -0.12),
                text=lk.label,
                showarrow=False,
                font=dict(size=9.5, color=color),
                bgcolor=p["plot_bg"],
                bordercolor=color,
                borderwidth=1,
                borderpad=2,
            )
        else:
            x0, y0 = zone_coords[lk.src]
            x1, y1 = zone_coords[lk.dst]
            hover = (
                f"<b>{lk.src} ↔ {lk.dst}</b><br>"
                f"Dual-Wired Physical I/O Cross-Link (Wheel Speed)<br>"
                f"Status: {lk.status}"
            )
            fig.add_trace(
                go.Scatter(
                    x=[x0, x1],
                    y=[y0 + (0.28 if y0 > 0 else -0.28), y1 + (0.28 if y1 > 0 else -0.28)],
                    mode="lines",
                    line=dict(color=color, width=1.6, dash="dash"),
                    hoverinfo="text",
                    text=[hover, hover],
                    showlegend=False,
                )
            )

    # 3. Four Zone Status Cards (rendered as styled annotations + interactive scatter targets)
    zx_list, zy_list, zhover = [], [], []
    for z in snapshot["zones"]:
        x, y = zone_coords[z.id]
        col = STATUS_COLORS.get(z.status, p["accent"])
        bg_tint = p["zone_card_bg"].get(z.status, p["bg_card"])
        zx_list.append(x)
        zy_list.append(y)
        zhover.append(
            f"<b>{z.label} ({z.id})</b><br>"
            f"Status: <b>{z.status}</b> ({z.status_reason})<br>"
            f"Power Domain: {z.power_domain} | Caps: {', '.join(z.capabilities)}<br>"
            f"CPU: {z.cpu_pct:.1f}% | Mem: {z.mem_pct:.1f}% | Temp: {z.temp_c:.1f} °C<br>"
            f"RTT: {z.rtt_ms:.2f} ms | Loss: {z.packet_loss_pct:.2f}%<br>"
            f"Active: {z.active_services} | Degraded: {z.degraded_services} | Failed: {z.failed_services}"
        )
        fig.add_annotation(
            x=x,
            y=y,
            text=(
                f"<b>{z.label}</b><br>"
                f"<span style='color:{col}'><b>● {z.status}</b></span> · {z.power_domain}<br>"
                f"CPU {z.cpu_pct:.0f}% · Mem {z.mem_pct:.0f}% · {z.temp_c:.0f}°C<br>"
                f"Svc Active {z.active_services}/{z.total_services} · Fail {z.failed_services}"
            ),
            showarrow=False,
            font=dict(size=11, color=p["text_primary"]),
            bgcolor=p["bg_card"],
            bordercolor=col,
            borderwidth=2.2,
            borderpad=9,
        )
        # Subtle colored status halo behind each card
        fig.add_shape(
            type="rect",
            x0=x - 0.56,
            y0=y - 0.31,
            x1=x + 0.56,
            y1=y + 0.31,
            fillcolor=bg_tint,
            line=dict(color=col, width=0),
            layer="below",
        )

    fig.add_trace(
        go.Scatter(
            x=zx_list,
            y=zy_list,
            mode="markers",
            marker=dict(size=70, opacity=0.01),
            hoverinfo="text",
            hovertext=zhover,
            showlegend=False,
        )
    )

    # 4. Central Supervisor (CVC) Node inside the vehicle
    cvc_hover = (
        f"<b>{sup['label']}</b><br>"
        f"Global Health Monitor, Fault Classifier & Fallback Host<br>"
        f"CPU Limit: {sup['cpu_limit_pct']:.0f}% | Mem Limit: {sup['mem_limit_pct']:.0f}%<br>"
        f"Hosted Fallback Services: {sup['hosted_count']}"
    )
    fig.add_trace(
        go.Scatter(
            x=[0.0],
            y=[0.0],
            mode="markers+text",
            marker=dict(
                size=52,
                symbol="hexagon",
                color=p["bg_card"],
                line=dict(color=p["accent"], width=3),
            ),
            text=["<b>CVC</b>"],
            textposition="middle center",
            textfont=dict(size=13, color=p["accent"]),
            hoverinfo="text",
            hovertext=[cvc_hover],
            showlegend=False,
        )
    )
    fig.add_annotation(
        x=0.0,
        y=-0.27,
        text=f"Central Supervisor<br>Fallback: {sup['hosted_count']}",
        showarrow=False,
        font=dict(size=9.5, color=p["text_primary"]),
        bgcolor=p["bg_card"],
        bordercolor=p["accent"],
        borderwidth=1,
        borderpad=3,
    )

    fig.update_layout(
        height=440,
        margin=dict(l=8, r=8, t=16, b=10),
        xaxis=dict(range=[-1.95, 1.95], visible=False, fixedrange=True),
        yaxis=dict(range=[-1.35, 1.35], visible=False, fixedrange=True),
    )
    return style_plotly(fig, mode)


def _build_performance_overview(history: list[dict], total_services: int, mode: str | None = None) -> go.Figure:
    """Plot live Service Availability (%) and Mean Zone CPU (%) over simulation time."""
    p = get_palette(mode)
    df = pd.DataFrame(history)
    df["avail_pct"] = (df["active_services"] + df["degraded_services"]) / max(total_services, 1) * 100.0
    df["mean_cpu"] = df[["FL_cpu", "FR_cpu", "RL_cpu", "RR_cpu"]].mean(axis=1)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["t_s"],
            y=df["avail_pct"],
            mode="lines+markers",
            name="Service Availability (%)",
            fill="tozeroy",
            line=dict(color=p["accent"], width=2.4),
            marker=dict(size=4),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["t_s"],
            y=df["mean_cpu"],
            mode="lines",
            name="Mean Zone CPU (%)",
            line=dict(color="#10B981", width=2.0, dash="dash"),
        )
    )
    fig.update_layout(
        height=255,
        margin=dict(l=16, r=16, t=22, b=18),
        xaxis_title="Simulation Time (s)",
        yaxis=dict(title="Percent (%)", range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return style_plotly(fig, mode)


def render_overview(isim: InteractiveSim) -> None:
    """Render Page 1: System Overview."""
    snap = build_architecture_snapshot(isim.sim)
    totals = snap["totals"]
    mode = get_theme_mode()
    p = get_palette(mode)

    render_page_header(
        title="System Overview — Automotive Zonal E/E Architecture",
        subtitle=(
            "Fault-Resilient Service Continuation across four vehicle zones (Z1–Z4) "
            "and the Central Supervisor (CVC)."
        ),
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=False,
    )

    # Emit real-time toast alerts for newly detected warnings/faults/recoveries
    for alert in pop_new_alert_messages(isim)[:3]:
        st.toast(f"{alert['icon']} [{alert['t_s']:.2f}s] {alert['src']} → {alert['dst']}: {alert['message']}")

    # Quick simulation time-step + Live Demo Theater toolbar
    ctrl_c1, ctrl_c2, ctrl_c3, ctrl_c4, ctrl_c5, ctrl_c6 = st.columns([1.0, 1.0, 1.2, 1.4, 1.4, 1.2])
    with ctrl_c1:
        if st.button("Step +1.0 s", width="stretch", key="ov_step_1"):
            isim.step_seconds(1.0)
            st.rerun()
    with ctrl_c2:
        if st.button("Step +5.0 s", width="stretch", key="ov_step_5"):
            isim.step_seconds(5.0)
            st.rerun()
    with ctrl_c3:
        if st.button("Reset to t = 0", width="stretch", key="ov_reset"):
            isim.reset(strategy=isim.strategy, seed=isim.seed, fault_id="FREE")
            st.rerun()
    with ctrl_c4:
        if st.button("▶ Demo: FL Controller Loss", width="stretch", key="ov_demo_ctrl"):
            isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
            isim.step_seconds(1.5)
            isim.inject_fault_now("ctrl_fail", "FL", severity="Critical", duration_s=None)
            isim.demo_active = True
            st.rerun()
    with ctrl_c5:
        if st.button("▶ Demo: FL CPU Overload", width="stretch", key="ov_demo_cpu"):
            isim.reset(strategy="proposed", seed=1000, fault_id="FREE")
            isim.step_seconds(1.5)
            isim.inject_fault_now("cpu_overload", "FL", severity="High", duration_s=15.0, intensity={"extra_cpu_pct": 70.0, "ramp_s": 1.5})
            isim.demo_active = True
            st.rerun()
    with ctrl_c6:
        if isim.demo_active:
            if st.button("⏸ Stop Demo", width="stretch", key="ov_demo_stop"):
                isim.demo_active = False
                st.rerun()
        else:
            st.caption(f"Strategy: **{snap['strategy']}**")

    # Top System-Wide KPI Cards
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    with k1:
        render_metric_card(
            "System Health",
            snap["system_health"],
            snap["system_health"],
            "Vehicle E/E readiness",
            "Aggregates zone health, link state, and critical P0/P1 outputs.",
            icon="🛡️",
        )
    with k2:
        svc_st = "Healthy" if totals["failed"] == 0 else "Critical"
        render_metric_card(
            "Active Services",
            f"{totals['active']} / {totals['services']}",
            svc_st,
            "Full-output functions",
            "Services delivering valid real-time output across Z1–Z4.",
            icon="⚙️",
        )
    with k3:
        fail_st = "Healthy" if totals["failed"] == 0 else "Failed"
        render_metric_card(
            "Failed Services",
            str(totals["failed"]),
            fail_st,
            "Services without output",
            "Crashed, hung, or isolated services awaiting recovery.",
            icon="⚠️",
        )
    with k4:
        cpu_st = "Healthy" if totals["mean_cpu_pct"] < 75 else ("Warning" if totals["mean_cpu_pct"] < 85 else "Critical")
        render_metric_card(
            "Mean Zone CPU",
            f"{totals['mean_cpu_pct']:.1f}%",
            cpu_st,
            "Compute utilization",
            "OS, services, standbys, and transient bursts across Z1–Z4.",
            icon="🖥️",
        )
    with k5:
        tmp_st = "Healthy" if totals["peak_temp_c"] < 85 else ("Warning" if totals["peak_temp_c"] < 95 else "Critical")
        render_metric_card(
            "Peak Zone Temp",
            f"{totals['peak_temp_c']:.1f} °C",
            tmp_st,
            "Thermal headroom",
            "Highest ECU temperature driven by ambient + CPU thermal lag.",
            icon="🌡️",
        )
    with k6:
        net_st = "Healthy" if totals["max_rtt_ms"] <= 5.0 and totals["max_loss_pct"] <= 2.0 else "Warning"
        render_metric_card(
            "Max Link RTT / Loss",
            f"{totals['max_rtt_ms']:.2f} ms / {totals['max_loss_pct']:.1f}%",
            net_st,
            "1000BASE-T1 latency",
            "Worst zone-to-CVC round-trip delay and frame loss.",
            icon="🌐",
        )

    # Main Architecture Diagram (Left) + Performance Overview & Live Message Bus (Right)
    col_diag, col_right = st.columns([1.45, 1.05])
    with col_diag:
        h_left, h_right = st.columns([1.6, 1.4])
        with h_left:
            st.markdown("#### Vehicle Architecture & Live Flow")
        with h_right:
            view_mode = st.radio(
                "View",
                ["Animated Flow", "Plotly Telemetry"],
                horizontal=True,
                label_visibility="collapsed",
                key="ov_arch_view_mode",
            )
        if view_mode == "Animated Flow":
            flows = extract_active_flows(isim.sim)
            svg_html = build_animated_topology_html(snap, flows, mode=mode)
            components.html(svg_html, height=442, scrolling=False)
        else:
            fig = _build_architecture_figure(snap, mode)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    with col_right:
        st.markdown("#### Performance Overview")
        perf_fig = _build_performance_overview(isim.history, totals["services"], mode)
        st.plotly_chart(perf_fig, width="stretch", config={"displayModeBar": False})

        st.markdown("#### Live Zone ↔ Supervisor Message Bus")
        msgs = extract_protocol_messages(isim.sim, limit=6)
        if msgs:
            lvl_colors = {
                "CRITICAL": "#EF4444",
                "WARNING": "#F59E0B",
                "RECOVERY": "#10B981",
                "INFO": p["accent"],
            }
            ev_html = "".join(
                f"<div style='font-size:0.80rem;padding:5px 0;border-bottom:1px solid {p['border']};'>"
                f"{m['icon']} <code style='color:{p['accent']};'>t={m['t_s']:.2f}s</code> "
                f"<span style='color:{lvl_colors[m['level']]};font-weight:700;'>[{m['src']} → {m['dst']}]</span> "
                f"{html.escape(m['message'])}</div>"
                for m in msgs
            )
        else:
            ev_html = (
                f"<div style='font-size:0.82rem;color:{p['text_muted']};'>"
                "Nominal 100 ms heartbeats active (`Z1–Z4 → CVC`). Click <b>▶ Demo: FL Controller Loss</b> or "
                "<b>▶ Demo: FL CPU Overload</b> above to watch live warning messages & recovery animations!</div>"
            )
        st.markdown(
            f"<div class='ee-zone-card' style='padding:12px 14px;'>{ev_html}</div>",
            unsafe_allow_html=True,
        )

    # Four Zone Detail Cards (Z1 - Z4) + Central Supervisor Summary
    st.markdown("#### Zone Controller Telemetry Cards (Z1 – Z4)")
    zcols = st.columns(4)
    for col, z in zip(zcols, snap["zones"]):
        border_col = STATUS_COLORS.get(z.status, p["accent"])
        hb_text = "OK" if z.heartbeat_ok else f"LOST ({z.hb_misses})"
        with col:
            st.markdown(
                f"""
                <div class="ee-zone-card" style="border-top: 3px solid {border_col};">
                    <div class="ee-card-header">
                        <span style="font-weight:700;font-size:0.94rem;color:{p['text_primary']};">{html.escape(z.label)}</span>
                        {status_badge_html(z.status)}
                    </div>
                    <div class="ee-card-desc" style="min-height:30px;">
                        Power: <b>{html.escape(z.power_domain)}</b> · {html.escape(z.status_reason)}
                    </div>
                    <div class="ee-zone-grid">
                        <div>
                            <div class="ee-stat-label">CPU Usage</div>
                            <div class="ee-stat-val">{z.cpu_pct:.1f}%</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Memory Usage</div>
                            <div class="ee-stat-val">{z.mem_pct:.1f}%</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Temperature</div>
                            <div class="ee-stat-val">{z.temp_c:.1f} °C</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Network RTT</div>
                            <div class="ee-stat-val">{z.rtt_ms:.2f} ms</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Packet Loss</div>
                            <div class="ee-stat-val">{z.packet_loss_pct:.2f}%</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Heartbeat</div>
                            <div class="ee-stat-val">{html.escape(hb_text)}</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Active Services</div>
                            <div class="ee-stat-val">{z.active_services} / {z.total_services}</div>
                        </div>
                        <div>
                            <div class="ee-stat-label">Failed Services</div>
                            <div class="ee-stat-val">{z.failed_services}</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with st.expander("Architecture & Research Guide (For Non-Automotive Readers)"):
        st.markdown(
            """
            - **Four Zonal Controllers (`Z1 FL`, `Z2 FR`, `Z3 RL`, `Z4 RR`)**: Execute vehicle software services and interface directly with local sensors/actuators.
            - **Central Supervisor (`CVC`)**: Monitors zone heartbeats (`100 ms`), classifies faults (`F1`–`F6`), checks target feasibility, orchestrates software reallocation, and hosts degraded fallback modes.
            - **Physical vs. Software Boundary**: Software functions can migrate across healthy zones, **but physical sensors, actuators, single-wired harnesses, and power domains cannot be relocated by software**:
              - **Class A (Software-Only)**: Movable to any capable healthy zone.
              - **Class B (Dual-Wired I/O)**: Wheel-speed sensors are dual-wired (`FL ↔ FR`, `RL ↔ RR`), allowing safe migration if one controller fails.
              - **Class C (Single-Wired I/O)**: Physical I/O is lost with the zone, so the system enters a defined **Controlled Degradation** mode rather than claiming false recovery.
            """
        )

    # Smooth auto-advance when a 1-click Live Demo Scenario is playing
    if getattr(isim, "demo_active", False):
        if snap["t_now"] < 14.0 and isim.current_step < isim.sim.n:
            time.sleep(0.35)
            isim.step_seconds(0.5)
            st.rerun()
        else:
            isim.demo_active = False
