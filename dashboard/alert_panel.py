"""Severity-Based Cockpit Alert Panel, 4-Pattern Audio Synthesis & SQLite History."""
from __future__ import annotations

import base64
import html
import io
import wave

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from dashboard.theme import get_palette, style_plotly
from engine.alert_manager import AlertManager

ALERT_COLORS = {
    "INFO": "#2563EB",
    "WARNING": "#EA580C",
    "CRITICAL": "#DC2626",
    "FAILED": "#B91C1C",
    "RESOLVED": "#16A34A",
}


def synthesize_chime_wav(severity: str = "WARNING", volume: float = 0.75) -> bytes:
    """Synthesize severity-specific 16-bit mono WAV bytes (INFO or volume<=0 returns b'')."""
    vol = max(0.0, min(1.0, float(volume)))
    sev = (severity or "INFO").upper()
    if sev == "INFO" or vol <= 0.0:
        return b""

    sr = 22050
    if sev == "WARNING":
        # Single soft beep
        notes = [(660.0, 0.16)]
    elif sev == "CRITICAL":
        # Distinct double beep
        notes = [(880.0, 0.11), (0.0, 0.06), (880.0, 0.13)]
    elif sev == "FAILED":
        # Urgent finite 4-pulse repeating pattern (bounded, never infinite)
        notes = [
            (980.0, 0.10), (0.0, 0.045),
            (740.0, 0.10), (0.0, 0.045),
            (980.0, 0.10), (0.0, 0.045),
            (740.0, 0.14),
        ]
    else:
        return b""

    chunks: list[np.ndarray] = []
    amp = 0.42 * vol
    for freq, dur in notes:
        n = int(sr * dur)
        t = np.linspace(0.0, dur, n, endpoint=False)
        if freq <= 0.0:
            chunks.append(np.zeros(n, dtype=np.float32))
        else:
            env = np.minimum(1.0, t / 0.010) * np.exp(-4.0 * t)
            tone = amp * np.sin(2.0 * np.pi * freq * t) * env
            chunks.append(tone.astype(np.float32))

    pcm = (np.concatenate(chunks) * 32767.0).clip(-32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def emit_cockpit_chime(severity: str = "WARNING", volume: float = 0.75) -> bool:
    """Play severity-specific audio safely via parent AudioContext + HTML5 audio fallback."""
    wav_bytes = synthesize_chime_wav(severity, volume=volume)
    if not wav_bytes:
        return False

    wav_b64 = base64.b64encode(wav_bytes).decode("ascii")
    vol = max(0.0, min(1.0, float(volume)))
    sev = severity.upper()
    if sev == "WARNING":
        seq = "[660]"
    elif sev == "CRITICAL":
        seq = "[880, 880]"
    else:
        seq = "[980, 740, 980, 740]"

    components.html(
        f"""
        <audio id="zonal_chime_audio" autoplay playsinline src="data:audio/wav;base64,{wav_b64}"></audio>
        <script>
        (function() {{
          try {{
            const a = document.getElementById("zonal_chime_audio");
            if (a) {{
              a.volume = {vol:.2f};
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
              const freqs = {seq};
              freqs.forEach((f, idx) => {{
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                osc.type = "sine";
                osc.frequency.value = f;
                gain.gain.setValueAtTime({0.14 * vol:.3f}, ctx.currentTime + idx * 0.15);
                gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + idx * 0.15 + 0.12);
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.start(ctx.currentTime + idx * 0.15);
                osc.stop(ctx.currentTime + idx * 0.15 + 0.12);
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
    return True


def build_fingerprint_figure(fingerprint: dict[str, float], dtc_code: str, severity: str, mode: str | None = None) -> go.Figure:
    """Render a compact 6-signal anomaly fingerprint horizontal bar chart."""
    p = get_palette(mode)
    labels = list(fingerprint.keys())
    values = list(fingerprint.values())
    bar_col = ALERT_COLORS.get(severity.upper(), "#EA580C")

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
        height=220,
        margin=dict(l=12, r=12, t=34, b=14),
        xaxis=dict(range=[0, 108], title="Anomaly (%)"),
        yaxis=dict(autorange="reversed"),
        showlegend=False,
    )
    return style_plotly(fig, mode)


def render_dtc_alert_banner(
    diag_report: dict,
    alert_mgr: AlertManager | None = None,
    key_prefix: str = "alert",
) -> None:
    """Display clean rectangular Cockpit Alert Panel, Audio Controls & Alert History."""
    p = get_palette()
    diagnoses = diag_report.get("diagnoses", [])

    if alert_mgr is not None:
        sync = st.session_state.get("_last_alert_sync")
        active_alerts = sync["active_alerts"] if sync else list(alert_mgr.active_incidents.values())
    else:
        active_alerts = []

    if not diagnoses and not active_alerts:
        return

    # 1. Primary Active Alert Card + Fingerprint
    if diagnoses:
        top = diagnoses[0]
        sev = top.get("severity_level", "WARNING").upper()
        accent_col = ALERT_COLORS.get(sev, "#EA580C")
        match_alert = next(
            (a for a in active_alerts if a["fault_code"] == top["fault_code"] and a["affected_zone"] == top["target"]),
            None,
        )
        ack_str = "Acknowledged" if (match_alert and match_alert["acknowledged"]) else "Unacknowledged"
        rec_str = match_alert["recovery_status"] if match_alert else "Monitoring"
        ts_str = f"t={match_alert['sim_time_s']:.2f}s ({match_alert['created_at']})" if match_alert else f"t={diag_report.get('t_now', 0.0):.2f}s"

        col_card, col_fp = st.columns([1.65, 1.0])
        with col_card:
            st.markdown(
                f"""
                <div style="background:{p['bg_card']};border:1px solid {p['border']};border-left:5px solid {accent_col};border-radius:6px;padding:12px 14px;margin-bottom:10px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                        <span style="font-weight:700;font-size:0.96rem;color:{accent_col};">
                            {html.escape(sev)} · {html.escape(top['dtc_code'])} [{html.escape(top['fault_code'])}]
                        </span>
                        <span style="font-size:0.76rem;font-weight:600;color:{p['text_muted']};">
                            {html.escape(ack_str)} · {html.escape(ts_str)}
                        </span>
                    </div>
                    <div style="font-size:0.88rem;font-weight:700;color:{p['text_primary']};margin-bottom:4px;">
                        {html.escape(top['category'])} — Affected Zone: {html.escape(top['target'])}
                    </div>
                    <div style="font-size:0.83rem;color:{p['text_secondary']};margin-bottom:6px;">
                        <b>Diagnosis:</b> {html.escape(top['root_cause'])}<br>
                        <b>Recovery Status:</b> <span style="color:#16A34A;font-weight:600;">{html.escape(rec_str)}</span>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;">
                        <div style="background:{p['bg_card_2']};border:1px solid rgba(220,38,38,0.28);border-radius:4px;padding:7px 9px;">
                            <div style="font-size:0.71rem;font-weight:700;color:#DC2626;">CONVENTIONAL MONITOR</div>
                            <div style="font-size:0.78rem;color:{p['text_secondary']};">{html.escape(top['conventional_behavior'])}</div>
                        </div>
                        <div style="background:{p['bg_card_2']};border:1px solid rgba(22,163,74,0.30);border-radius:4px;padding:7px 9px;">
                            <div style="font-size:0.71rem;font-weight:700;color:#16A34A;">PROPOSED USP</div>
                            <div style="font-size:0.78rem;color:{p['text_secondary']};">{html.escape(top['proposed_usp_behavior'])}</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Inline Acknowledge & Mute controls directly under the alert card
            if alert_mgr is not None and match_alert is not None:
                ac1, ac2, ac3 = st.columns([1.2, 1.0, 1.8])
                with ac1:
                    if not match_alert["acknowledged"]:
                        if st.button("Acknowledge Alert", key=f"{key_prefix}_ack_{match_alert['event_id']}", width="stretch"):
                            alert_mgr.acknowledge(match_alert["event_id"])
                            st.rerun()
                    else:
                        st.caption("✓ Operator acknowledged")
                with ac2:
                    mute_lbl = "Unmute Sound" if alert_mgr.muted else "Mute Sound"
                    if st.button(mute_lbl, key=f"{key_prefix}_mute_btn", width="stretch"):
                        alert_mgr.muted = not alert_mgr.muted
                        st.rerun()
                with ac3:
                    st.caption(f"Pattern: `{match_alert['sound_pattern']}` · Event `{match_alert['event_id']}`")

        with col_fp:
            fp_fig = build_fingerprint_figure(top["fingerprint"], top["dtc_code"], sev)
            st.plotly_chart(fp_fig, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_fp_chart")


def render_alert_management_drawer(alert_mgr: AlertManager, key_prefix: str = "drawer") -> None:
    """Compact Alert Controls & Persisted Active/Resolved Alert History panel."""
    with st.expander("🔔 Cockpit Alert Center & SQLite Alert History", expanded=False):
        c1, c2, c3, c4 = st.columns([1.2, 1.4, 1.1, 1.3])
        with c1:
            enabled = st.toggle(
                "Enable Cockpit Alerts",
                value=alert_mgr.alerts_enabled,
                key=f"{key_prefix}_enable_alerts",
            )
            alert_mgr.alerts_enabled = bool(enabled)
        with c2:
            vol_pct = st.slider(
                "Alert Volume (%)",
                min_value=0,
                max_value=100,
                value=int(round(alert_mgr.volume * 100)),
                step=5,
                key=f"{key_prefix}_vol_slider",
            )
            alert_mgr.volume = vol_pct / 100.0
        with c3:
            st.write("")
            if st.button("Unmute" if alert_mgr.muted else "Mute Audio", key=f"{key_prefix}_mute_toggle", width="stretch"):
                alert_mgr.muted = not alert_mgr.muted
                st.rerun()
        with c4:
            test_sev = st.selectbox("Test Pattern", ["WARNING", "CRITICAL", "FAILED"], key=f"{key_prefix}_test_sev")
            if st.button("Test Alert Sound", key=f"{key_prefix}_test_btn", width="stretch"):
                wav = synthesize_chime_wav(test_sev, volume=max(0.25, alert_mgr.volume))
                if wav:
                    emit_cockpit_chime(test_sev, volume=max(0.25, alert_mgr.volume))
                    st.audio(wav, format="audio/wav", autoplay=True)

        st.caption(
            "Audio rules: **INFO** = Silent · **WARNING** = Single soft beep · "
            "**CRITICAL** = Double beep · **FAILED** = Finite 4-pulse urgent sequence. "
            "If your browser blocks autoplay before interaction, click **Test Alert Sound** once to initialize audio."
        )

        hist_df = alert_mgr.get_history(limit=60)
        if hist_df.empty:
            st.info("No fault alerts recorded in SQLite yet.")
        else:
            active_df = hist_df[hist_df["is_active"] == 1]
            resolved_df = hist_df[hist_df["is_active"] == 0]
            t_act, t_res = st.tabs([f"Active Alerts ({len(active_df)})", f"Resolved / Past Alerts ({len(resolved_df)})"])
            cols = [
                "event_id",
                "sim_time_s",
                "severity",
                "dtc_code",
                "affected_zone",
                "fault_category",
                "sound_pattern",
                "acknowledged",
                "resolution_status",
                "recovery_status",
            ]
            with t_act:
                if active_df.empty:
                    st.success("No unresolved active alerts.")
                else:
                    st.dataframe(active_df[cols], width="stretch", hide_index=True)
                    if st.button("Acknowledge All Active", key=f"{key_prefix}_ack_all"):
                        alert_mgr.acknowledge_all_active()
                        st.rerun()
            with t_res:
                if resolved_df.empty:
                    st.caption("No resolved alerts recorded yet.")
                else:
                    st.dataframe(resolved_df[cols], width="stretch", hide_index=True)
