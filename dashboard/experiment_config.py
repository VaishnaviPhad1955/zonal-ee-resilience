"""Page 6: Experiment Configuration — Paired multi-strategy benchmark setup & execution."""
from __future__ import annotations

import streamlit as st

from dashboard.components import navigate_to, render_page_header, render_reset_confirmation
from database.db_manager import DBManager
from engine.architecture_view import build_architecture_snapshot
from engine.experiment_service import STRATEGY_LABELS, run_experiment_suite
from engine.session_sim import InteractiveSim
from zonal import params as zparams


def render_experiment_config(isim: InteractiveSim, db: DBManager) -> None:
    """Render Page 6: Experiment Configuration."""
    snap = build_architecture_snapshot(isim.sim)
    render_page_header(
        title="Experiment Configuration — Paired Multi-Strategy Evaluation",
        subtitle=(
            "Configure reproducible paired experiments comparing No Recovery, Conventional Recovery, "
            "and Proposed Recovery under identical initial conditions and fault scenarios."
        ),
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=True,
    )

    faults = zparams.load_faults()
    fault_ids = list(faults.keys())

    with st.form("exp_config_form"):
        st.markdown("#### Experiment Parameters")
        c1, c2 = st.columns(2)
        with c1:
            exp_name = st.text_input(
                "Experiment Name",
                value="CTRL-FAIL Paired Benchmark",
                key="exp_name_input",
            )
            n_zones = st.number_input(
                "Number of Vehicle Zones",
                min_value=4,
                max_value=4,
                value=len(isim.arch.zones),
                disabled=True,
                help="Fixed 4-zone reference architecture (FL, FR, RL, RR) + Central Supervisor (CVC).",
            )
            n_services = st.slider(
                "Number of Active Services",
                min_value=4,
                max_value=len(isim.arch.services),
                value=len(isim.arch.services),
                step=1,
                help="Select how many services from config/services.yaml to include in this experiment.",
            )
            fault_id = st.selectbox(
                "Fault Type",
                fault_ids,
                index=fault_ids.index("CTRL-FAIL") if "CTRL-FAIL" in fault_ids else 0,
                format_func=lambda fid: f"{fid} ({faults[fid]['kind']})",
            )
        with c2:
            zone_targets = [z.id for z in isim.arch.zones.values()]
            pds = sorted({z.power_domain for z in isim.arch.zones.values()})
            fault_target = st.selectbox(
                "Fault Target",
                ["Random (Paired Seed)", *zone_targets, *pds],
                help="Random (Paired Seed) draws the exact same target across all strategies for each seed.",
            )
            fault_severity = st.select_slider(
                "Fault Severity",
                options=["Low", "Medium", "High", "Critical"],
                value="Medium",
            )
            duration_s = st.slider(
                "Simulation Duration (s)",
                min_value=35.0,
                max_value=120.0,
                value=80.0,
                step=5.0,
            )
            r1, r2 = st.columns(2)
            with r1:
                repetitions = st.slider("Experiment Repetitions (Seeds)", min_value=1, max_value=30, value=5)
            with r2:
                seed_start = st.number_input("Starting Seed", min_value=1, max_value=99999, value=1000)

        strategies = st.multiselect(
            "Recovery Strategies to Compare",
            options=["none", "conventional", "proposed", "proposed_pred"],
            default=["none", "conventional", "proposed"],
            format_func=lambda s: STRATEGY_LABELS.get(s, s),
        )

        st.caption(
            "**Fairness Guarantee:** Every selected strategy executes on the same paired random seeds "
            "(identical background CPU bursts, sensor noise, fault timestamp, and fault target)."
        )

        b1, b2 = st.columns(2)
        with b1:
            save_only = st.form_submit_button("💾 Save Configuration Only", width="stretch")
        with b2:
            run_now = st.form_submit_button("▶ Save & Run Experiment Suite", type="primary", width="stretch")

    if save_only or run_now:
        if not strategies:
            st.error("Please select at least one recovery strategy before saving or running.")
        else:
            cfg = {
                "name": exp_name.strip() or f"{fault_id} Experiment",
                "n_zones": int(n_zones),
                "n_services": int(n_services),
                "fault_id": fault_id,
                "fault_target": fault_target,
                "fault_severity": fault_severity,
                "duration_s": float(duration_s),
                "repetitions": int(repetitions),
                "seed_start": int(seed_start),
                "strategies": list(strategies),
            }
            exp_id = db.save_experiment_config(cfg)

            if save_only:
                st.success(f"Saved experiment configuration **#{exp_id}: {cfg['name']}** to SQLite.")
            else:
                progress_bar = st.progress(0, text="Initializing paired simulation runs...")
                with st.spinner("Running paired discrete-time simulations..."):
                    def _cb(done: int, total: int, msg: str) -> None:
                        progress_bar.progress(done / max(total, 1), text=f"{msg} ({done}/{total})")

                    records, sample_traces = run_experiment_suite(cfg, progress_cb=_cb)
                db.save_experiment_runs(exp_id, records)
                st.session_state["selected_experiment_id"] = exp_id
                st.session_state["last_sample_traces"] = sample_traces
                st.session_state["last_sample_exp_id"] = exp_id
                progress_bar.empty()
                st.success(
                    f"Completed **{len(records)}** simulation runs for experiment **#{exp_id} ({cfg['name']})** "
                    "and saved results to SQLite."
                )

    if st.session_state.get("selected_experiment_id"):
        if st.button("📊 View Results in Phase 4 Evidence", key="exp_goto_results"):
            st.session_state["phase4_active_submode"] = "Results, Charts & Report Export"
            st.session_state["_sync_phase4"] = True
            navigate_to("Phase 4: Compare & Evidence")

    st.divider()
    st.markdown("#### Saved Experiment Configurations & History (SQLite)")
    exps_df = db.list_experiments()
    if exps_df.empty:
        st.info("No saved experiments yet. Configure and run an experiment above.")
    else:
        show_cols = [
            "id",
            "name",
            "created_at",
            "fault_id",
            "fault_target",
            "fault_severity",
            "duration_s",
            "repetitions",
            "completed_runs",
        ]
        st.dataframe(exps_df[show_cols], width="stretch", hide_index=True)

        del_id = st.selectbox(
            "Select Experiment to Delete (if needed)",
            exps_df["id"].tolist(),
            format_func=lambda eid: f"#{eid} — {exps_df.loc[exps_df['id'] == eid, 'name'].iloc[0]}",
            key="exp_del_select",
        )
        render_reset_confirmation(
            button_label="Delete Selected Experiment",
            confirm_key="exp_delete",
            warning_text=f"Permanently delete experiment #{del_id} and its stored runs from SQLite?",
            on_confirm=lambda: db.delete_experiment(int(del_id)),
        )
