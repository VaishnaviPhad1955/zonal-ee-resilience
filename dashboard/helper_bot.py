"""Compact sidebar Project Helper Bot for project-specific Q&A."""
from __future__ import annotations

import streamlit as st

from engine.project_helper import PRESET_QUESTIONS, answer_project_question


def render_helper_bot(isim, alert_mgr) -> None:
    """Render a compact, project-grounded Q&A Helper Bot inside the sidebar."""
    with st.expander("🤖 Project Helper Bot (Q&A)", expanded=False):
        st.caption("Ask project-specific questions about the 4-zone architecture, USP diagnosis, alerts, or live state.")
        preset = st.selectbox(
            "Quick Questions",
            ["-- Select a project question --", *PRESET_QUESTIONS],
            key="helper_bot_preset",
        )
        custom_q = st.text_input(
            "Or type your question",
            placeholder="e.g., Why did Driver fail? How does F3-LINK work?",
            key="helper_bot_input",
        )
        ask_clicked = st.button("Ask Helper Bot", key="helper_bot_ask", width="stretch")

        query = ""
        if ask_clicked and custom_q.strip():
            query = custom_q.strip()
        elif preset != "-- Select a project question --":
            query = preset

        if query:
            st.session_state["helper_bot_last_q"] = query
            st.session_state["helper_bot_last_a"] = answer_project_question(query, isim=isim, alert_mgr=alert_mgr)

        if st.session_state.get("helper_bot_last_a"):
            st.markdown(f"**Q:** {st.session_state['helper_bot_last_q']}")
            st.markdown(st.session_state["helper_bot_last_a"])
