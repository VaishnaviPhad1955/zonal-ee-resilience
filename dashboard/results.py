"""Page 7: Results and Performance Analysis — Real experiment metrics, charts & exports."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import navigate_to, render_metric_card, render_page_header
from dashboard.theme import get_palette, style_plotly
from database.db_manager import DBManager
from engine.architecture_view import build_architecture_snapshot
from engine.experiment_service import STRATEGY_LABELS
from engine.session_sim import InteractiveSim

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN_RUNS_PATH = ROOT / "results" / "campaign" / "runs.csv"
CAMPAIGN_SUMMARY_PATH = ROOT / "results" / "campaign" / "tables" / "summary_by_fault_strategy.csv"
EXPORT_DATASETS_DIR = ROOT / "results" / "datasets"
EXPORT_REPORTS_DIR = ROOT / "results" / "reports"


def _build_bar_metric(summary_df: pd.DataFrame, col: str, title: str, yaxis: str, color_col: str = "strategy_label") -> go.Figure:
    fig = px.bar(
        summary_df,
        x=color_col,
        y=col,
        color=color_col,
        text_auto=".2f",
        title=title,
        color_discrete_sequence=["#EF4444", "#F59E0B", "#10B981", "#22D3EE"],
    )
    fig.update_layout(
        height=330,
        margin=dict(l=20, r=20, t=42, b=20),
        showlegend=False,
        xaxis_title="Recovery Strategy",
        yaxis_title=yaxis,
    )
    return style_plotly(fig)


def _build_service_availability_heatmap(trace: dict, strat_label: str) -> go.Figure:
    """Plot service output states (0=NONE, 1=FULL, 2=DEG, 3=POL, 4=IMP) over time."""
    codes = trace["codes"]
    sids = trace["sids"]
    t = np.arange(codes.shape[1]) * 0.1  # downsampled by 10x from dt=0.01s

    fig = go.Figure(
        data=go.Heatmap(
            z=codes,
            x=t,
            y=sids,
            zmin=0,
            zmax=4,
            colorscale=[
                [0.00, "#EF4444"],  # 0: NONE / Lost
                [0.24, "#EF4444"],
                [0.25, "#10B981"],  # 1: FULL
                [0.49, "#10B981"],
                [0.50, "#F59E0B"],  # 2: DEGRADED
                [0.74, "#F59E0B"],
                [0.75, "#64748B"],  # 3: POLICY STOPPED
                [0.99, "#64748B"],
                [1.00, "#F97316"],  # 4: IMPAIRED
            ],
            colorbar=dict(
                title="Output State",
                tickvals=[0, 1, 2, 3, 4],
                ticktext=["Lost", "Full", "Degraded", "Policy Shed", "Impaired"],
            ),
        )
    )
    p = get_palette()
    fig.add_vline(x=trace["t0"], line_dash="dash", line_color=p["text_primary"])
    fig.update_layout(
        title=f"Service Availability Over Time — {strat_label} (Seed {trace['seed']})",
        height=410,
        margin=dict(l=20, r=20, t=44, b=20),
        xaxis_title="Simulation Time (s)",
        yaxis_title="Service ID",
    )
    return style_plotly(fig)


def _build_zone_health_trace(trace: dict, strat_label: str) -> go.Figure:
    """Plot zone CPU & Temperature over time from Sim.tick_rec."""
    rec = trace["tick_rec"]
    if not rec:
        return go.Figure()
    arr = np.array(rec)
    t = arr[:, 0]
    zids = trace["zids"]
    colors = ["#22D3EE", "#38BDF8", "#A78BFA", "#10B981"]

    fig = go.Figure()
    for i, zid in enumerate(zids):
        fig.add_trace(
            go.Scatter(x=t, y=arr[:, 1 + i], mode="lines", name=f"{zid} CPU (%)", line=dict(color=colors[i], width=2))
        )
    fig.add_vline(x=trace["t0"], line_dash="dash", line_color="#EF4444")
    fig.update_layout(
        title=f"Zone CPU Utilization Over Time — {strat_label} (Seed {trace['seed']})",
        height=330,
        margin=dict(l=20, r=20, t=44, b=20),
        xaxis_title="Simulation Time (s)",
        yaxis_title="CPU Utilization (%)",
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="right", x=1),
    )
    return style_plotly(fig)


def _df_to_markdown_table(df: pd.DataFrame) -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without external dependencies."""
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    rows = []
    for _, r in df.iterrows():
        vals = [f"{v:.3f}" if isinstance(v, float) else str(v) for v in r.tolist()]
        rows.append("| " + " | ".join(vals) + " |")
    return "\n".join([header, sep, *rows])


def _generate_markdown_report(exp_meta: pd.Series, runs_df: pd.DataFrame, summary_df: pd.DataFrame) -> str:
    """Build a genuine Markdown research summary report from actual simulation results."""
    lines = [
        f"# Research Experiment Report: {exp_meta['name']}",
        "",
        f"- **Experiment ID:** {exp_meta['id']}",
        f"- **Created At:** {exp_meta['created_at']}",
        f"- **Fault Scenario:** `{exp_meta['fault_id']}` (Target: `{exp_meta['fault_target']}`, Severity: `{exp_meta['fault_severity']}`)",
        f"- **Duration / Repetitions:** {exp_meta['duration_s']} s × {exp_meta['repetitions']} paired seeds (start seed `{exp_meta['seed_start']}`)",
        f"- **Total Completed Runs:** {len(runs_df)}",
        "",
        "## Strategy Comparison Summary (Mean Across Paired Seeds)",
        "",
        _df_to_markdown_table(summary_df),
        "",
        "## Key Engineering Observations",
        "",
    ]
    for _, row in summary_df.iterrows():
        lines.append(
            f"- **{row['strategy_label']}**: Continuity `{row['continuity_pct']:.2f}%`, "
            f"Recovery Rate `{row['recovery_rate_pct']:.2f}%`, Mean Recovery Time `{row['recovery_time_s']:.3f} s`, "
            f"Total Downtime `{row['downtime_s']:.3f} s`, Migrations `{row['migrations']:.1f}`, "
            f"Degraded `{row['degraded_count']:.1f}`, Policy Shed `{row['shed_count']:.1f}`."
        )
    lines.extend(
        [
            "",
            "> Note: All numbers above are actual outputs generated by the `zonal.sim.Sim` simulation engine under the parameters in `config/*.yaml`.",
        ]
    )
    return "\n".join(lines)


def render_results_analysis(isim: InteractiveSim, db: DBManager) -> None:
    """Render Page 7: Results and Performance Analysis."""
    snap = build_architecture_snapshot(isim.sim)
    render_page_header(
        title="Results & Performance Analysis — Quantitative Evaluation",
        subtitle=(
            "Analyze actual outputs from completed simulation experiments (SQLite) or inspect the "
            "pre-computed dissertation campaign dataset."
        ),
        system_health=snap["system_health"],
        t_now=snap["t_now"],
        show_home_btn=True,
    )

    exps_df = db.list_experiments()
    completed_exps = exps_df[exps_df["completed_runs"] > 0] if not exps_df.empty else pd.DataFrame()

    source_options = []
    if not completed_exps.empty:
        source_options.append("Completed SQLite Experiments")
    if CAMPAIGN_RUNS_PATH.exists():
        source_options.append("Pre-Computed Research Campaign (results/campaign)")

    if not source_options:
        st.warning(
            "No completed experiment results found yet. Go to **Experiment Configuration** to run a paired "
            "three-strategy simulation suite."
        )
        if st.button("Go to Experiment Configuration", key="res_goto_exp"):
            st.session_state["phase4_active_submode"] = "Configure & Run Experiments"
            st.session_state["_sync_phase4"] = True
            navigate_to("Phase 4: Compare & Evidence")
        return

    src = st.radio("Select Results Data Source", source_options, horizontal=True, key="res_source")

    if src == "Completed SQLite Experiments":
        exp_ids = completed_exps["id"].tolist()
        default_eid = st.session_state.get("selected_experiment_id")
        idx = exp_ids.index(default_eid) if default_eid in exp_ids else 0
        sel_eid = st.selectbox(
            "Select Experiment Run",
            exp_ids,
            index=idx,
            format_func=lambda eid: (
                f"#{eid} — {completed_exps.loc[completed_exps['id'] == eid, 'name'].iloc[0]} "
                f"({completed_exps.loc[completed_exps['id'] == eid, 'fault_id'].iloc[0]})"
            ),
            key="res_exp_select",
        )
        exp_meta = completed_exps[completed_exps["id"] == sel_eid].iloc[0]
        runs_df = db.get_experiment_runs(int(sel_eid))
        runs_df["strategy_label"] = runs_df["strategy"].map(lambda s: STRATEGY_LABELS.get(s, s))

        # Aggregate Comparison Table
        agg_cols = [
            "recovery_time_s",
            "downtime_s",
            "continuity_pct",
            "recovery_rate_pct",
            "dmr_p0p1_pct",
            "cpu_overhead_pct",
            "mem_overhead_pct",
            "net_overhead_mbps",
            "migrations",
            "degraded_count",
            "shed_count",
            "failed_recoveries",
        ]
        summary_df = (
            runs_df.groupby(["strategy", "strategy_label"], sort=False)[agg_cols]
            .mean()
            .reset_index()
        )

        # Top Highlight Cards (Proposed vs Best Baseline if available)
        prop_row = summary_df[summary_df["strategy"] == "proposed"]
        ref = prop_row.iloc[0] if not prop_row.empty else summary_df.iloc[0]

        k1, k2, k3, k4, k5 = st.columns(5)
        with k1:
            render_metric_card("Service Continuity", f"{ref['continuity_pct']:.1f}%", "Healthy" if ref["continuity_pct"] >= 80 else "Warning", ref["strategy_label"], "Share of post-fault time with valid (full or degraded) output.")
        with k2:
            render_metric_card("Recovery Rate", f"{ref['recovery_rate_pct']:.1f}%", "Healthy" if ref["recovery_rate_pct"] >= 80 else "Warning", ref["strategy_label"], "Services meeting manifest max_downtime_ms.")
        with k3:
            render_metric_card("Mean Recovery Time", f"{ref['recovery_time_s']:.3f} s", "Healthy", ref["strategy_label"], "Mean time from fault onset to restored output.")
        with k4:
            render_metric_card("P0/P1 Deadline Miss", f"{ref['dmr_p0p1_pct']:.2f}%", "Healthy" if ref["dmr_p0p1_pct"] < 1.0 else "Warning", ref["strategy_label"], "Deadline miss ratio across critical P0 and P1 services.")
        with k5:
            render_metric_card("CPU / Mem Overhead", f"{ref['cpu_overhead_pct']:.1f}% / {ref['mem_overhead_pct']:.1f}%", "Healthy", ref["strategy_label"], "Standby redundancy compute and memory footprint.")

        st.markdown("#### Strategy Comparison Table (Mean Across Paired Seeds)")
        st.dataframe(summary_df.round(3), width="stretch", hide_index=True)

        # Interactive Comparison Charts
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(_build_bar_metric(summary_df, "recovery_time_s", "Recovery Time Comparison", "Time (s)"), width="stretch", config={"displayModeBar": False})
            st.plotly_chart(_build_bar_metric(summary_df, "continuity_pct", "Service Continuity Comparison", "Continuity (%)"), width="stretch", config={"displayModeBar": False})
        with c2:
            st.plotly_chart(_build_bar_metric(summary_df, "downtime_s", "Total Service Downtime Comparison", "Downtime (s)"), width="stretch", config={"displayModeBar": False})
            ovh_melt = summary_df.melt(
                id_vars=["strategy_label"],
                value_vars=["cpu_overhead_pct", "mem_overhead_pct"],
                var_name="Overhead Metric",
                value_name="Percent (%)",
            )
            ovh_fig = px.bar(
                ovh_melt,
                x="strategy_label",
                y="Percent (%)",
                color="Overhead Metric",
                barmode="group",
                title="CPU & Memory Redundancy Overhead",
                color_discrete_sequence=["#22D3EE", "#38BDF8"],
            )
            ovh_fig.update_layout(
                height=330,
                margin=dict(l=20, r=20, t=42, b=20),
                xaxis_title="Recovery Strategy",
            )
            st.plotly_chart(style_plotly(ovh_fig), width="stretch", config={"displayModeBar": False})

        # Time-Series Traces (Available when run in current session)
        traces = st.session_state.get("last_sample_traces")
        if traces and st.session_state.get("last_sample_exp_id") == sel_eid:
            st.markdown("#### Detailed Time-Series Traces (First Paired Seed)")
            tr_strat = st.selectbox(
                "Select Strategy Trace",
                list(traces.keys()),
                format_func=lambda s: STRATEGY_LABELS.get(s, s),
                key="res_trace_strat",
            )
            tr = traces[tr_strat]
            tcol1, tcol2 = st.columns([1.2, 1.0])
            with tcol1:
                st.plotly_chart(_build_service_availability_heatmap(tr, STRATEGY_LABELS.get(tr_strat, tr_strat)), width="stretch", config={"displayModeBar": False})
            with tcol2:
                st.plotly_chart(_build_zone_health_trace(tr, STRATEGY_LABELS.get(tr_strat, tr_strat)), width="stretch", config={"displayModeBar": False})

        # Export CSV & Research Report
        st.markdown("#### Export Experiment Dataset & Research Report")
        EXPORT_DATASETS_DIR.mkdir(parents=True, exist_ok=True)
        EXPORT_REPORTS_DIR.mkdir(parents=True, exist_ok=True)

        csv_bytes = runs_df.drop(columns=["raw_metrics_json"], errors="ignore").to_csv(index=False).encode("utf-8")
        report_md = _generate_markdown_report(exp_meta, runs_df, summary_df)

        e1, e2 = st.columns(2)
        with e1:
            if st.download_button(
                "⬇ Export Results CSV",
                data=csv_bytes,
                file_name=f"experiment_{sel_eid}_runs.csv",
                mime="text/csv",
                width="stretch",
            ):
                (EXPORT_DATASETS_DIR / f"experiment_{sel_eid}_runs.csv").write_bytes(csv_bytes)
        with e2:
            if st.download_button(
                "⬇ Generate & Download Research Report (.md)",
                data=report_md.encode("utf-8"),
                file_name=f"experiment_{sel_eid}_report.md",
                mime="text/markdown",
                width="stretch",
            ):
                (EXPORT_REPORTS_DIR / f"experiment_{sel_eid}_report.md").write_text(report_md, encoding="utf-8")

    else:
        # Pre-Computed Research Campaign Viewer (clearly labeled!)
        st.info(
            "**Dataset Label:** Displaying the pre-computed 1,560-run dissertation campaign from "
            "`results/campaign/runs.csv` (13 fault scenarios × 4 strategies × 30 paired seeds)."
        )
        camp_df = pd.read_csv(CAMPAIGN_RUNS_PATH)
        camp_df["strategy_label"] = camp_df["strategy"].map(lambda s: STRATEGY_LABELS.get(s, s))
        fault_opts = sorted(camp_df["fault"].unique().tolist())
        sel_faults = st.multiselect("Filter Fault Scenarios", fault_opts, default=fault_opts[:6], key="camp_fault_filter")
        f_df = camp_df[camp_df["fault"].isin(sel_faults)] if sel_faults else camp_df

        fig_imp = px.box(
            f_df,
            x="fault",
            y="p0p1_valid_frac",
            color="strategy_label",
            title="Fault Impact Comparison — P0/P1 Valid Output Share Across Strategies (30 Seeds)",
            color_discrete_sequence=["#EF4444", "#F59E0B", "#10B981", "#22D3EE"],
        )
        fig_imp.update_layout(
            height=420,
            margin=dict(l=20, r=20, t=44, b=20),
            xaxis_title="Fault Scenario",
            yaxis_title="P0/P1 Valid Output Share (0–1)",
        )
        st.plotly_chart(style_plotly(fig_imp), width="stretch", config={"displayModeBar": False})

        if CAMPAIGN_SUMMARY_PATH.exists():
            st.markdown("#### Campaign Summary Table (`tables/summary_by_fault_strategy.csv`)")
            st.dataframe(pd.read_csv(CAMPAIGN_SUMMARY_PATH), width="stretch", hide_index=True)

        csv_camp = f_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "⬇ Export Filtered Campaign CSV",
            data=csv_camp,
            file_name="campaign_filtered_runs.csv",
            mime="text/csv",
        )
