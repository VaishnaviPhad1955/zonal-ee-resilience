"""Dual-mode (Light Professional & Dark) automotive engineering UI theme."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

DARK_PALETTE = {
    "mode": "dark",
    "bg_primary": "#0B1120",
    "bg_sidebar": "#0F172A",
    "bg_card": "#131C31",
    "bg_card_2": "#18233C",
    "bg_header": "rgba(11, 17, 32, 0.92)",
    "border": "#24324D",
    "accent": "#38BDF8",
    "accent_blue": "#0EA5E9",
    "text_primary": "#F8FAFC",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "btn_bg": "#16213A",
    "btn_hover": "#1E2D4D",
    "btn_text": "#E2E8F0",
    "plot_bg": "#131C31",
    "plot_panel": "#0F172A",
    "plot_grid": "rgba(148, 163, 184, 0.12)",
    "shadow": "0 1px 3px rgba(0, 0, 0, 0.35)",
    "zone_card_bg": {
        "Healthy": "rgba(22, 163, 74, 0.11)",
        "Warning": "rgba(234, 88, 12, 0.13)",
        "Critical": "rgba(220, 38, 38, 0.15)",
        "Failed": "rgba(185, 28, 28, 0.18)",
    },
    "car_fill": "#172542",
    "car_stroke": "#38BDF8",
    "car_glass": "#0D172B",
}

LIGHT_PALETTE = {
    "mode": "light",
    "bg_primary": "#F4F6F9",
    "bg_sidebar": "#FFFFFF",
    "bg_card": "#FFFFFF",
    "bg_card_2": "#F8FAFC",
    "bg_header": "rgba(244, 246, 249, 0.94)",
    "border": "#DCE3EC",
    "accent": "#1D4ED8",
    "accent_blue": "#0284C7",
    "text_primary": "#0F172A",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
    "btn_bg": "#FFFFFF",
    "btn_hover": "#F1F5F9",
    "btn_text": "#1E293B",
    "plot_bg": "#FFFFFF",
    "plot_panel": "#F8FAFC",
    "plot_grid": "rgba(15, 23, 42, 0.07)",
    "shadow": "0 1px 3px rgba(15, 23, 42, 0.06)",
    "zone_card_bg": {
        "Healthy": "rgba(22, 163, 74, 0.08)",
        "Warning": "rgba(234, 88, 12, 0.10)",
        "Critical": "rgba(220, 38, 38, 0.10)",
        "Failed": "rgba(185, 28, 28, 0.12)",
    },
    "car_fill": "#EFF6FF",
    "car_stroke": "#1D4ED8",
    "car_glass": "#DBEAFE",
}

STATUS_STYLE: dict[str, tuple[str, str]] = {
    "Healthy": ("#15803D", "rgba(22, 163, 74, 0.11)"),
    "Warning": ("#C2410C", "rgba(234, 88, 12, 0.12)"),
    "Critical": ("#DC2626", "rgba(220, 38, 38, 0.12)"),
    "Failed": ("#B91C1C", "rgba(185, 28, 28, 0.14)"),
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
    """Apply consistent Light Professional or Dark styling to any Plotly figure."""
    p = get_palette(mode)
    fig.update_layout(
        paper_bgcolor=p["plot_bg"],
        plot_bgcolor=p["plot_panel"],
        font=dict(color=p["text_primary"], size=11, family="Inter, Segoe UI, sans-serif"),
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
    """Inject crisp automotive engineering CSS into Streamlit."""
    p = get_palette(mode)
    is_light = p["mode"] == "light"
    active_radio_bg = "rgba(29, 78, 216, 0.08)" if is_light else "rgba(56, 189, 248, 0.12)"
    st.markdown(
        f"""
        <style>
        html, body, [class*="css"] {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
        }}
        .stApp {{
            background-color: {p['bg_primary']};
            color: {p['text_primary']};
        }}
        .block-container {{
            padding-top: 1.4rem !important;
            padding-bottom: 1.5rem !important;
            max-width: 1440px;
        }}
        [data-testid="stSidebar"] {{
            background-color: {p['bg_sidebar']};
            border-right: 1px solid {p['border']};
        }}
        [data-testid="stHeader"] {{
            background-color: {p['bg_header']};
            border-bottom: 1px solid {p['border']};
        }}

        h1, h2, h3, h4, h5 {{
            color: {p['text_primary']} !important;
            letter-spacing: -0.015em;
            font-weight: 700 !important;
            margin-top: 0.1rem !important;
            margin-bottom: 0.3rem !important;
        }}
        p, li, label, .stMarkdown, .stCaption, span {{
            color: {p['text_secondary']};
        }}

        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div,
        .stNumberInput input {{
            background-color: {p['bg_card']} !important;
            color: {p['text_primary']} !important;
            border-color: {p['border']} !important;
            border-radius: 6px !important;
        }}
        [data-testid="stSidebar"] div[role="radiogroup"] > label {{
            border-radius: 6px;
            padding: 6px 10px;
            margin-bottom: 2px;
            font-size: 0.90rem;
        }}
        [data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
            background-color: {active_radio_bg};
            border-left: 3px solid {p['accent']};
            font-weight: 600;
        }}

        .ee-card {{
            background: {p['bg_card']};
            border: 1px solid {p['border']};
            border-radius: 8px;
            padding: 12px 15px;
            margin-bottom: 8px;
            box-shadow: {p['shadow']};
        }}
        .ee-card-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 4px;
            gap: 6px;
        }}
        .ee-card-title {{
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {p['text_muted']};
        }}
        .ee-card-value {{
            font-size: 1.42rem;
            font-weight: 700;
            color: {p['text_primary']};
            font-variant-numeric: tabular-nums;
            font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            margin: 2px 0 3px 0;
            white-space: nowrap;
        }}
        .ee-card-meaning {{
            font-size: 0.78rem;
            color: {p['accent']};
            font-weight: 600;
        }}
        .ee-card-desc {{
            font-size: 0.73rem;
            color: {p['text_muted']};
            line-height: 1.32;
            margin-top: 2px;
        }}

        .ee-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            border: 1px solid currentColor;
            white-space: nowrap;
        }}

        .ee-zone-card {{
            background: {p['bg_card']};
            border: 1px solid {p['border']};
            border-radius: 8px;
            padding: 14px 16px;
            margin-bottom: 12px;
            box-shadow: {p['shadow']};
        }}
        .ee-zone-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 8px 14px;
            margin-top: 10px;
        }}
        .ee-stat-label {{
            font-size: 0.69rem;
            color: {p['text_muted']};
            text-transform: uppercase;
            letter-spacing: 0.04em;
            font-weight: 600;
        }}
        .ee-stat-val {{
            font-size: 0.92rem;
            font-weight: 600;
            color: {p['text_primary']};
            font-variant-numeric: tabular-nums;
            font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        }}

        hr {{
            border-color: {p['border']} !important;
        }}

        .stButton > button {{
            border-radius: 6px;
            border: 1px solid {p['border']};
            background-color: {p['btn_bg']};
            color: {p['btn_text']};
            font-weight: 600;
            font-size: 0.84rem;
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
