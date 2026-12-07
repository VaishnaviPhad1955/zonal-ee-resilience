"""Reusable UI components: metric cards, status badges, headers, and confirmations."""
from __future__ import annotations

import html
import streamlit as st

from dashboard.theme import STATUS_STYLE, get_palette, get_theme_mode


def navigate_to(page_name: str) -> None:
    """Switch active dashboard page and keep the sidebar radio synchronized."""
    st.session_state["active_page"] = page_name
    st.session_state["_sync_nav"] = True
    st.rerun()


def status_badge_html(status: str) -> str:
    """Return a clean rectangular engineering status badge."""
    fg, bg = STATUS_STYLE.get(status, ("#1D4ED8", "rgba(29, 78, 216, 0.10)"))
    safe = html.escape(status)
    return (
        f'<span class="ee-badge" style="color:{fg};background-color:{bg};">'
        f"{safe}</span>"
    )


def render_metric_card(
    name: str,
    value: str,
    status: str,
    meaning: str,
    explanation: str,
    icon: str = "",
) -> None:
    """Render an automotive KPI card with name, value, status, meaning, and explanation."""
    badge = status_badge_html(status)
    prefix = f"{html.escape(icon)} " if icon else ""
    st.markdown(
        f"""
        <div class="ee-card">
            <div class="ee-card-header">
                <span class="ee-card-title">{prefix}{html.escape(name)}</span>
                {badge}
            </div>
            <div class="ee-card-value">{html.escape(value)}</div>
            <div class="ee-card-meaning">{html.escape(meaning)}</div>
            <div class="ee-card-desc">{html.escape(explanation)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str,
    system_health: str,
    t_now: float,
    show_home_btn: bool = False,
) -> None:
    """Render a clean engineering header bar with clock, system status, and theme toggle."""
    p = get_palette()
    mode = get_theme_mode()
    col_title, col_status, col_theme = st.columns([3.4, 1.35, 0.75])
    with col_title:
        st.markdown(f"### {title}")
        st.caption(subtitle)
    with col_status:
        badge = status_badge_html(system_health)
        st.markdown(
            f"""
            <div style="text-align:right;padding-top:4px;">
                <div style="font-size:0.74rem;color:{p['text_muted']};margin-bottom:4px;font-weight:600;">
                    SIM TIME: <code style="color:{p['accent']};font-weight:700;">t = {t_now:.2f} s</code>
                </div>
                <div>System Status: {badge}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_theme:
        st.write("")
        toggle_lbl = "Dark UI" if mode == "light" else "Light UI"
        if st.button(toggle_lbl, key="hdr_theme_toggle", width="stretch", help="Switch between Light Professional and Dark themes"):
            st.session_state["theme_mode"] = "dark" if mode == "light" else "light"
            st.rerun()

    if show_home_btn:
        if st.button("← Return to System Overview", key=f"back_home_{title}"):
            navigate_to("System Overview")
    st.markdown(
        f"<div style='margin:4px 0 10px 0;border-bottom:1px solid {p['border']};'></div>",
        unsafe_allow_html=True,
    )


def render_reset_confirmation(
    button_label: str,
    confirm_key: str,
    warning_text: str,
    on_confirm,
) -> None:
    """Two-step confirmation control for destructive actions like resetting simulation."""
    flag = f"confirm_{confirm_key}"
    if not st.session_state.get(flag, False):
        if st.button(button_label, key=f"btn_{confirm_key}", width="stretch"):
            st.session_state[flag] = True
            st.rerun()
    else:
        st.warning(warning_text)
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Confirm", key=f"yes_{confirm_key}", width="stretch"):
                st.session_state[flag] = False
                on_confirm()
                st.rerun()
        with c2:
            if st.button("Cancel", key=f"no_{confirm_key}", width="stretch"):
                st.session_state[flag] = False
                st.rerun()
