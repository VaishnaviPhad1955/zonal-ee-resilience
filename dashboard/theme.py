"""Dual-mode (Dark & Light) automotive UI theme, palettes, and Plotly styling helpers."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

DARK_PALETTE = {
    "mode": "dark",
    "bg_primary": "#0A0F1E",
    "bg_sidebar": "#0E1629",
    "bg_card": "#152038",
    "bg_card_2": "#111A2E",
    "bg_header": "rgba(10, 15, 30, 0.88)",
    "border": "rgba(56, 189, 248, 0.22)",
    "accent": "#22D3EE",
    "accent_blue": "#38BDF8",
    "text_primary": "#F8FAFC",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "btn_bg": "#16233D",
    "btn_hover": "#1C2E50",
    "btn_text": "#E2E8F0",
    "plot_bg": "#0E1629",
    "plot_panel": "#111A2E",
    "plot_grid": "rgba(148, 163, 184, 0.14)",
    "shadow": "0 4px 16px rgba(2, 6, 23, 0.35)",
    "zone_card_bg": {
        "Healthy": "rgba(16, 185, 129, 0.14)",
        "Warning": "rgba(245, 158, 11, 0.16)",
        "Critical": "rgba(249, 115, 22, 0.18)",
        "Failed": "rgba(239, 68, 68, 0.18)",
    },
    "car_fill": "#162844",
    "car_stroke": "#38BDF8",
    "car_glass": "#0B1528",
}

LIGHT_PALETTE = {
    "mode": "light",
    "bg_primary": "#F3F7FC",
    "bg_sidebar": "#EAF1FB",
    "bg_card": "#FFFFFF",
    "bg_card_2": "#F8FAFC",
    "bg_header": "rgba(243, 247, 252, 0.92)",
    "border": "rgba(37, 99, 235, 0.16)",
    "accent": "#2563EB",
    "accent_blue": "#0284C7",
    "text_primary": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
    "btn_bg": "#FFFFFF",
    "btn_hover": "#EFF6FF",
    "btn_text": "#1E293B",
    "plot_bg": "#FFFFFF",
    "plot_panel": "#F8FAFC",
    "plot_grid": "rgba(15, 23, 42, 0.08)",
    "shadow": "0 4px 14px rgba(15, 23, 42, 0.06)",
    "zone_card_bg": {
        "Healthy": "rgba(16, 185, 129, 0.13)",
        "Warning": "rgba(245, 158, 11, 0.16)",
        "Critical": "rgba(249, 115, 22, 0.16)",
        "Failed": "rgba(239, 68, 68, 0.15)",
    },
    "car_fill": "#DBEAFE",
    "car_stroke": "#2563EB",
    "car_glass": "#93C5FD",
}

STATUS_STYLE: dict[str, tuple[str, str]] = {
    "Healthy": ("#16A34A", "rgba(22, 163, 74, 0.12)"),
    "Warning": ("#EA580C", "rgba(234, 88, 12, 0.14)"),
    "Critical": ("#DC2626", "rgba(220, 38, 38, 0.14)"),
    "Failed": ("#B91C1C", "rgba(185, 28, 28, 0.16)"),
}


def get_theme_mode() -> str:
    """Return active UI mode ('light' default for Light Professional, or 'dark')."""
    mode = st.session_state.get("theme_mode", "light")
    return "dark" if mode == "dark" else "light"


def get_palette(mode: str | None = None) -> dict:
    """Return color palette dictionary for the active theme mode."""
    m = mode or get_theme_mode()
    return LIGHT_PALETTE if m == "light" else DARK_PALETTE


def style_plotly(fig: go.Figure, mode: str | None = None) -> go.Figure:
    """Apply consistent Dark or Light styling to any Plotly figure."""
    p = get_palette(mode)
    fig.update_layout(
        paper_bgcolor=p["plot_bg"],
        plot_bgcolor=p["plot_panel"],
        font=dict(color=p["text_primary"], size=11),
        hoverlabel=dict(
            bgcolor=p["bg_card"],
            bordercolor=p["accent"],
            font=dict(color=p["text_primary"], size=12),
        ),
    )
    fig.update_xaxes(gridcolor=p["plot_grid"], zerolinecolor=p["plot_grid"])
    fig.update_yaxes(gridcolor=p["plot_grid"], zerolinecolor=p["plot_grid"])
    return fig


def apply_theme(mode: str | None = None) -> None:
    """Inject complete Dark or Light automotive CSS into Streamlit."""
    p = get_palette(mode)
    is_light = p["mode"] == "light"
    active_radio_bg = "rgba(37, 99, 235, 0.12)" if is_light else "rgba(34, 211, 238, 0.14)"
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {p['bg_primary']};
            color: {p['text_primary']};
        }}
        [data-testid="stSidebar"] {{
            background-color: {p['bg_sidebar']};
            border-right: 1px solid {p['border']};
        }}
        [data-testid="stHeader"] {{
            background-color: {p['bg_header']};
            backdrop-filter: blur(8px);
        }}

        h1, h2, h3, h4, h5 {{
            color: {p['text_primary']} !important;
            letter-spacing: -0.015em;
        }}
        p, li, label, .stMarkdown, .stCaption, span {{
            color: {p['text_secondary']};
        }}

        /* Inputs & Selectboxes */
        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div,
        .stNumberInput input {{
            background-color: {p['bg_card']} !important;
            color: {p['text_primary']} !important;
            border-color: {p['border']} !important;
        }}
        [data-testid="stSidebar"] div[role="radiogroup"] > label {{
            border-radius: 8px;
            padding: 4px 8px;
            margin-bottom: 2px;
        }}
        [data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
            background-color: {active_radio_bg};
            border-left: 3px solid {p['accent']};
        }}

        /* Automotive KPI & Zone Cards */
        .ee-card {{
            background: linear-gradient(180deg, {p['bg_card']} 0%, {p['bg_card_2']} 100%);
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 14px 16px;
            margin-bottom: 12px;
            box-shadow: {p['shadow']};
        }}
        .ee-card-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 6px;
            gap: 6px;
        }}
        .ee-card-title {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {p['text_muted']};
        }}
        .ee-card-value {{
            font-size: 1.48rem;
            font-weight: 700;
            color: {p['text_primary']};
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            margin: 2px 0 6px 0;
        }}
        .ee-card-meaning {{
            font-size: 0.81rem;
            color: {p['accent']};
            font-weight: 600;
            margin-bottom: 2px;
        }}
        .ee-card-desc {{
            font-size: 0.77rem;
            color: {p['text_muted']};
            line-height: 1.38;
        }}

        /* Status Pill Badge */
        .ee-badge {{
            display: inline-block;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            border: 1px solid currentColor;
            white-space: nowrap;
        }}

        /* Zone Telemetry Card */
        .ee-zone-card {{
            background: {p['bg_card']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 15px 17px;
            margin-bottom: 14px;
            box-shadow: {p['shadow']};
        }}
        .ee-zone-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 8px 14px;
            margin-top: 10px;
        }}
        .ee-stat-label {{
            font-size: 0.71rem;
            color: {p['text_muted']};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .ee-stat-val {{
            font-size: 0.94rem;
            font-weight: 600;
            color: {p['text_primary']};
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        }}

        hr {{
            border-color: {p['border']} !important;
        }}

        /* Buttons */
        .stButton > button {{
            border-radius: 8px;
            border: 1px solid {p['border']};
            background-color: {p['btn_bg']};
            color: {p['btn_text']};
            font-weight: 500;
        }}
        .stButton > button:hover {{
            border-color: {p['accent']};
            background-color: {p['btn_hover']};
            color: {p['text_primary']};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
