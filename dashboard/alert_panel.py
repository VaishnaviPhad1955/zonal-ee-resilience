"""Unique post-detection Automotive DTC Alert, Signal Fingerprint & Decision Diff panel."""
from __future__ import annotations

import base64
import html
import io
import wave

import numpy as np
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from dashboard.theme import get_palette, style_plotly


def synthesize_chime_wav(severity: str = "CRITICAL") -> bytes:
    """Synthesize a crisp automotive cockpit chime as 16-bit mono WAV bytes."""
    sr = 22050
    if severity == "CRITICAL":
        notes = [(880.0, 0.11), (0.0, 0.04), (660.0, 0.11), (0.0, 0.04), (880.0, 0.14)]
    elif severity == "RECOVERY":
        notes = [(523.25, 0.10), (0.0, 0.03), (659.25, 0.14)]
    else:
        notes = [(660.0, 0.11), (0.0, 0.04), (880.0, 0.13)]

    chunks: list[np.ndarray] = []
    for freq, dur in notes:
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        if freq <= 0.0:
            chunks.append(np.zeros(n, dtype=np.float32))
        else:
            env = np.minimum(1.0, t / 0.012) * np.exp(-5.0 * t)
            tone = 0.38 * np.sin(2.0 * np.pi * freq * t) * env
            chunks.append(tone.astype(np.float32))

    pcm = (np.concatenate(chunks) * 32767.0).clip(-32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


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


def emit_cockpit_chime(severity: str = "WARNING") -> None:
    """Play synthesized cockpit chime using parent-window AudioContext + HTML5 audio fallback."""
    wav_b64 = base64.b64encode(synthesize_chime_wav(severity)).decode("ascii")
    freq_seq = "[880, 660, 880]" if severity == "CRITICAL" else "[660, 880]"
    components.html(
        f"""
        <audio id="zonal_chime_audio" autoplay playsinline src="data:audio/wav;base64,{wav_b64}"></audio>
        <script>
        (function() {{
          try {{
            const a = document.getElementById("zonal_chime_audio");
            if (a) {{
              a.volume = 0.75;
              const p = a.play();
              if (p && p.catch) p.catch(() => {{}});
            }}
          }} catch (e) {{}}
          try {{
            const targetWin = (window.parent && window.parent !== window) ? window.parent : window;
            const AudioCtx = targetWin.AudioContext || targetWin.webkitAudioContext || window.AudioContext || window.webkitAudioContext;
            if (!AudioCtx) return;
            const ctx = targetWin.__zonalAudioCtx || new AudioCtx();
            targetWin.__zonalAudioCtx = ctx;
            const playSeq = () => {{
              const freqs = {freq_seq};
              freqs.forEach((f, idx) => {{
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                osc.type = "sine";
                osc.frequency.value = f;
                gain.gain.setValueAtTime(0.08, ctx.currentTime + idx * 0.14);
                gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + idx * 0.14 + 0.12);
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.start(ctx.currentTime + idx * 0.14);
                osc.stop(ctx.currentTime + idx * 0.14 + 0.12);
              }});
            }};
            if (ctx.state === "suspended") {{
              ctx.resume().then(playSeq).catch(() => {{}});
            }} else {{
              playSeq();
            }}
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

    # Trigger cockpit chime when a brand-new fault signature triggers
    current_sigs = {f"{d['fault_code']}::{d['target']}" for d in diagnoses}
    prev_sigs = st.session_state.get("active_alert_signatures", set())
    if current_sigs - prev_sigs and st.session_state.get("cockpit_sound_on", True):
        emit_cockpit_chime(sev)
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
