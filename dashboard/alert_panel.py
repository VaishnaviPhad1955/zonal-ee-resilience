"""Unique post-detection Automotive DTC Alert, Signal Fingerprint & Decision Diff panel."""
from __future__ import annotations

import html
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from dashboard.theme import get_palette, style_plotly


def build_fingerprint_figure(fingerprint: dict[str, float], dtc_code: str, severity: str, mode: str | None = None) -> go.Figure:
    """Render a compact 6-signal anomaly fingerprint bar chart for the detected fault."""
    p = get_palette(mode)
    labels = list(fingerprint.keys())
    values = list(fingerprint.values())
    bar_col = "#EF4444" if severity == "CRITICAL" else "#F59E0B"

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker=dict(
                color=[bar_col if v >= 45 else p["accent"] for v in values],
                line=dict(color=p["border"], width=1),
            ),
            text=[f"{v:.0f}%" for v in values],
            textposition="auto",
        )
    )
    fig.update_layout(
        title=f"Fault Fingerprint ({dtc_code})",
        height=230,
        margin=dict(l=12, r=12, t=34, b=14),
        xaxis=dict(range=[0, 108], title="Anomaly (%)"),
        yaxis=dict(autorange="reversed"),
        showlegend=False,
    )
    return style_plotly(fig, mode)


def _emit_cockpit_chime(severity: str) -> None:
    """Synthesize a brief non-intrusive automotive cockpit chime via Web Audio API."""
    freq_seq = "[880, 660, 880]" if severity == "CRITICAL" else "[660, 880]"
    components.html(
        f"""
        <script>
        (function() {{
          try {{
            const AudioCtx = window.AudioContext || window.webkitAudioContext;
            if (!AudioCtx) return;
            const ctx = new AudioCtx();
            const freqs = {freq_seq};
            freqs.forEach((f, idx) => {{
              const osc = ctx.createOscillator();
              const gain = ctx.createGain();
              osc.type = "sine";
              osc.frequency.value = f;
              gain.gain.setValueAtTime(0.06, ctx.currentTime + idx * 0.14);
              gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + idx * 0.14 + 0.12);
              osc.connect(gain);
              gain.connect(ctx.destination);
              osc.start(ctx.currentTime + idx * 0.14);
              osc.stop(ctx.currentTime + idx * 0.14 + 0.12);
            }});
          }} catch (e) {{}}
        }})();
        </script>
        """,
        height=0,
    )


def render_dtc_alert_banner(diag_report: dict, key_prefix: str = "alert") -> None:
    """Display the Automotive DTC Alert Card, Signal Fingerprint & Conventional-vs-Proposed Diff."""
    diagnoses = diag_report.get("diagnoses", [])
    if not diagnoses:
        st.session_state["active_alert_signatures"] = set()
        return

    p = get_palette()
    top = diagnoses[0]
    sev = top.get("severity_level", "WARNING")
    accent_col = "#EF4444" if sev == "CRITICAL" else "#F59E0B"
    icon = "🚨" if sev == "CRITICAL" else "⚠️"

    # Trigger optional cockpit chime only when a new fault signature appears
    current_sigs = {f"{d['fault_code']}::{d['target']}" for d in diagnoses}
    prev_sigs = st.session_state.get("active_alert_signatures", set())
    if current_sigs - prev_sigs and st.session_state.get("cockpit_sound_on", True):
        _emit_cockpit_chime(sev)
    st.session_state["active_alert_signatures"] = current_sigs

    col_card, col_fp = st.columns([1.65, 1.0])
    with col_card:
        st.markdown(
            f"""
            <div class="ee-zone-card" style="border: 1.5px solid {accent_col}; border-left: 6px solid {accent_col};">
                <div class="ee-card-header">
                    <span style="font-weight:800;font-size:1.0rem;color:{accent_col};">
                        {icon} COCKPIT FAULT ALERT · {html.escape(top['dtc_code'])} [{html.escape(top['fault_code'])}]
                    </span>
                    <span class="ee-badge" style="color:{accent_col};background:rgba(239,68,68,0.12);">
                        {html.escape(sev)} · {top['confidence_pct']}% CONFIDENCE
                    </span>
                </div>
                <div style="font-size:0.90rem;font-weight:700;color:{p['text_primary']};margin-bottom:4px;">
                    {html.escape(top['category'])} — {html.escape(top['target'])}
                </div>
                <div style="font-size:0.84rem;color:{p['text_secondary']};margin-bottom:8px;">
                    <b>Root Cause:</b> {html.escape(top['root_cause'])}
                </div>
                <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;">
                    <div style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.28);border-radius:8px;padding:8px 10px;">
                        <div style="font-size:0.72rem;font-weight:700;color:#EF4444;text-transform:uppercase;">❌ Conventional Monitor</div>
                        <div style="font-size:0.79rem;color:{p['text_secondary']};margin-top:2px;">{html.escape(top['conventional_behavior'])}</div>
                    </div>
                    <div style="background:rgba(16,185,129,0.09);border:1px solid rgba(16,185,129,0.32);border-radius:8px;padding:8px 10px;">
                        <div style="font-size:0.72rem;font-weight:700;color:#10B981;text-transform:uppercase;">✅ Proposed USP Response</div>
                        <div style="font-size:0.79rem;color:{p['text_secondary']};margin-top:2px;">{html.escape(top['proposed_usp_behavior'])}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_fp:
        fp_fig = build_fingerprint_figure(top["fingerprint"], top["dtc_code"], sev)
        st.plotly_chart(fp_fig, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_fp_chart")
