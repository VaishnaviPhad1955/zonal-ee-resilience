#!/usr/bin/env python3
"""Statistics + figures for the campaign.  Usage: python analysis/analyze.py results/campaign
Inputs : runs.csv, services.csv, sensitivity_runs.csv (optional)
Outputs: tables/*.csv, figures/*.png, SUMMARY.md  (inside the campaign folder)
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

STR = ["none", "conventional", "proposed", "proposed_pred"]
COL = {"none": "#8c8c8c", "conventional": "#d95f02", "proposed": "#1b9e77", "proposed_pred": "#7570b3"}
rng = np.random.default_rng(0)


def boot_ci(x, n=4000):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) == 0: return (np.nan, np.nan)
    m = rng.choice(x, (n, len(x))).mean(1)
    return tuple(np.percentile(m, [2.5, 97.5]))


def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); adj = np.empty(m); run = 0
    for i, k in enumerate(o):
        run = max(run, (m - i) * p[k]); adj[k] = min(1, run)
    return adj


def main(d):
    d = Path(d); (d / "tables").mkdir(exist_ok=True); (d / "figures").mkdir(exist_ok=True)
    R = pd.read_csv(d / "runs.csv"); S = pd.read_csv(d / "services.csv")
    T = 80.0 - 21.0  # nominal post-fault window; exact per-run window used below
    S["win"] = S["invalid_s"] + S["full_s"] + S["degraded_s"] + S["policy_s"]
    # affected set from the unprotected arm (same seed = same environment)
    aff = S[(S.strategy == "none") & (S.invalid_s > 0)][["fault", "seed", "service"]].assign(affected=1)
    S = S.merge(aff, how="left", on=["fault", "seed", "service"]); S["affected"] = S["affected"].fillna(0).astype(int)
    S["ok"] = (S.interruption_s <= S.max_downtime_s) & S.recovered
    S["avail"] = (S.full_s + S.degraded_s) / S.win          # full or degraded function
    S["uncontrolled"] = S.invalid_s / S.win
    A = S[S.affected == 1]
    # ---- per run (seed) aggregates over the affected set --------------------------------
    g = A.groupby(["fault", "strategy", "seed"])
    per = g.agg(n_aff=("service", "size"), succ=("ok", "mean"), all_ok=("ok", "all"), cont=("uncontrolled", lambda x: 1 - x.mean()),
                avail=("avail", "mean"), int_max=("interruption_s", "max")).reset_index()
    per = per.merge(R[["fault", "strategy", "seed", "detection_s", "p0_interruption_s", "p1_interruption_s", "dmr_p0p1",
                       "degraded_s", "policy_s", "migrations", "false_failovers", "shed", "oom_kills"]], on=["fault", "strategy", "seed"], how="right")
    per.to_csv(d / "tables" / "per_run_affected.csv", index=False)
    # ---- Table 1: summary ---------------------------------------------------------------
    rows = []
    for (f, s), x in per.groupby(["fault", "strategy"], sort=False):
        a = A[(A.fault == f) & (A.strategy == s)]
        ci = boot_ci(x.cont.dropna())
        rows.append(dict(fault=f, strategy=s, runs=len(x), affected_svc_per_run=x.n_aff.mean(),
                         detection_median_s=x.detection_s.median(),
                         p0_int_median_s=x.p0_interruption_s.median(), p0_int_p95_s=x.p0_interruption_s.quantile(.95),
                         p1_int_median_s=x.p1_interruption_s.median(), p1_int_p95_s=x.p1_interruption_s.quantile(.95),
                         recovery_success_pct=100 * a.ok.mean() if len(a) else np.nan, n_affected_svc=len(a),
                         uncontrolled_interruption_pct=100 * (1 - x.cont.mean()) if x.cont.notna().any() else np.nan,
                         cont_ci_lo=ci[0], cont_ci_hi=ci[1],
                         full_or_degraded_pct=100 * x.avail.mean() if x.avail.notna().any() else np.nan,
                         dmr_p0p1_pct=100 * x.dmr_p0p1.mean(), degraded_s=x.degraded_s.mean(), policy_s=x.policy_s.mean(),
                         migrations=x.migrations.mean(), false_failovers=x.false_failovers.mean()))
    T1 = pd.DataFrame(rows); T1.to_csv(d / "tables" / "summary_by_fault_strategy.csv", index=False)
    # ---- Table 2: paired tests ----------------------------------------------------------
    tests = []
    for f in per.fault.unique():
        for a_, b_ in [("conventional", "none"), ("proposed", "conventional"), ("proposed_pred", "proposed")]:
            for met in ["cont", "p0_interruption_s", "p1_interruption_s", "dmr_p0p1"]:
                u = per[(per.fault == f) & (per.strategy == a_)].set_index("seed")[met]
                v = per[(per.fault == f) & (per.strategy == b_)].set_index("seed")[met]
                df = pd.concat([u, v], axis=1, keys=["a", "b"]).dropna()
                if len(df) < 5: continue
                diff = df.a - df.b
                if (diff == 0).all():
                    p = 1.0; rb = 0.0
                else:
                    w = stats.wilcoxon(df.a, df.b, zero_method="wilcox", method="auto"); p = w.pvalue
                    pos = diff[diff > 0].abs().rank().sum() if (diff > 0).any() else 0
                    ranks = diff[diff != 0].abs().rank(); pos = ranks[diff[diff != 0] > 0].sum(); neg = ranks[diff[diff != 0] < 0].sum()
                    rb = (pos - neg) / (pos + neg)
                ci = boot_ci(diff)
                tests.append(dict(fault=f, comparison=f"{a_} vs {b_}", metric=met, n_pairs=len(df), mean_a=df.a.mean(), mean_b=df.b.mean(),
                                  mean_diff=diff.mean(), diff_ci_lo=ci[0], diff_ci_hi=ci[1], wilcoxon_p=p, rank_biserial=rb))
    T2 = pd.DataFrame(tests); T2["p_holm"] = holm(T2.wilcoxon_p.values)
    T2.to_csv(d / "tables" / "paired_tests.csv", index=False)
    # Fisher: share of seeds in which every affected service met its max downtime
    fr = []
    for f in per.fault.unique():
        for a_, b_ in [("conventional", "none"), ("proposed", "conventional"), ("proposed_pred", "proposed")]:
            x = per[(per.fault == f) & (per.strategy == a_) & per.n_aff.notna()]; y = per[(per.fault == f) & (per.strategy == b_) & per.n_aff.notna()]
            if len(x) == 0: continue
            ka, kb = int(x.all_ok.sum()), int(y.all_ok.sum())
            tab = [[ka, len(x) - ka], [kb, len(y) - kb]]
            fr.append(dict(fault=f, comparison=f"{a_} vs {b_}", seeds_all_ok_a=f"{ka}/{len(x)}", seeds_all_ok_b=f"{kb}/{len(y)}",
                           fisher_p=stats.fisher_exact(tab)[1], odds_ratio=stats.fisher_exact(tab)[0]))
    F2 = pd.DataFrame(fr); F2["p_holm"] = holm(F2.fisher_p.values); F2.to_csv(d / "tables" / "fisher_all_services_ok.csv", index=False)
    # ---- FREE run: false positives and overhead ----------------------------------------
    fr_ = R[R.fault == "FREE"].groupby("strategy").agg(runs=("seed", "size"), cpu_mean=("cpu_mean", "mean"), mem_mean=("mem_mean", "mean"),
          standby_cpu=("standby_cpu", "mean"), standby_mem=("standby_mem", "mean"), sync_mbps=("sync_mbps", "mean"),
          false_declarations=("false_declarations", "sum"), alarms=("alarms", "sum"), shed=("shed", "sum"),
          migrations=("migrations", "sum"), false_failovers=("false_failovers", "sum"),
          dmr_all_pct=("dmr_all", lambda x: 100 * x.mean())).reindex(STR)
    fr_.to_csv(d / "tables" / "fault_free_overhead.csv")
    # ---- predictor ---------------------------------------------------------------------
    pr = R[(R.fault == "CTRL-PRE") & (R.strategy == "proposed_pred")]
    pred = dict(runs=len(pr), alarm_before_failure_pct=100 * pr.alarm_lead_s.notna().mean(), lead_median_s=pr.alarm_lead_s.median(),
                lead_min_s=pr.alarm_lead_s.min(), lead_p05_s=pr.alarm_lead_s.quantile(.05))
    pd.Series(pred).to_csv(d / "tables" / "predictor_summary.csv", header=False)
    # ---- sensitivity -------------------------------------------------------------------
    sens = None
    if (d / "sensitivity_runs.csv").exists():
        Z = pd.read_csv(d / "sensitivity_runs.csv")
        sens = Z.groupby(["fault", "wtag"]).agg(valid_frac=("p0p1_valid_frac", "mean"), p1_int=("p1_interruption_s", "mean"),
                                                p0_int=("p0_interruption_s", "mean"), dmr=("dmr_p0p1", "mean")).reset_index()
        sens.to_csv(d / "tables" / "weight_sensitivity.csv", index=False)
    figures(d, R, per, T1, sens)
    summary(d, T1, T2, F2, fr_, pred, sens)


def figures(d, R, per, T1, sens):
    faults = [f for f in R.fault.unique() if f != "FREE"]
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    # F1: uncontrolled interruption of affected services
    fig, ax = plt.subplots(figsize=(10, 4)); w = 0.2
    for i, s in enumerate(STR):
        y = [T1[(T1.fault == f) & (T1.strategy == s)].uncontrolled_interruption_pct.values[0] for f in faults]
        ax.bar(np.arange(len(faults)) + (i - 1.5) * w, y, w, label=s, color=COL[s])
    ax.set_xticks(range(len(faults))); ax.set_xticklabels(faults, rotation=35, ha="right")
    ax.set_ylabel("share of post-fault time with invalid output\n(affected services, mean of 30 runs) [%]"); ax.legend(frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(); fig.savefig(d / "figures" / "F1_uncontrolled_interruption.png", dpi=150); plt.close(fig)
    # F2: P0 / P1 longest interruption (median, p95 whisker)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4), sharey=False)
    for ax, k, ttl in zip(axs, ["p0", "p1"], ["P0 (wheel speed)", "P1 (lighting)"]):
        for i, s in enumerate(STR):
            sub = [T1[(T1.fault == f) & (T1.strategy == s)] for f in faults]
            med = np.array([x[f"{k}_int_median_s"].values[0] for x in sub]); p95 = np.array([x[f"{k}_int_p95_s"].values[0] for x in sub])
            ax.errorbar(np.arange(len(faults)) + (i - 1.5) * w, med, yerr=[np.zeros(len(med)), np.maximum(p95 - med, 0)], fmt="o", ms=3.5,
                        color=COL[s], label=s, capsize=2, lw=1)
        ax.set_yscale("symlog", linthresh=0.1); ax.set_xticks(range(len(faults))); ax.set_xticklabels(faults, rotation=45, ha="right")
        ax.set_title(ttl); ax.set_ylabel("longest interruption [s]  (median, bar to p95)")
    axs[0].legend(frameon=False, fontsize=8); fig.tight_layout(); fig.savefig(d / "figures" / "F2_interruption_P0_P1.png", dpi=150); plt.close(fig)
    # F3: heatmap of full-or-degraded availability
    M = np.array([[T1[(T1.fault == f) & (T1.strategy == s)].full_or_degraded_pct.values[0] for s in STR] for f in faults])
    fig, ax = plt.subplots(figsize=(5.6, 5)); im = ax.imshow(M, vmin=0, vmax=100, cmap="viridis", aspect="auto")
    ax.set_xticks(range(4)); ax.set_xticklabels(STR, rotation=25, ha="right"); ax.set_yticks(range(len(faults))); ax.set_yticklabels(faults)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if not np.isnan(M[i, j]): ax.text(j, i, f"{M[i, j]:.0f}", ha="center", va="center", color="w" if M[i, j] < 60 else "k", fontsize=8)
    fig.colorbar(im, label="affected services with full or degraded function [%]"); fig.tight_layout()
    fig.savefig(d / "figures" / "F3_availability_heatmap.png", dpi=150); plt.close(fig)
    # F4: predictor lead time
    pr = R[(R.fault == "CTRL-PRE") & (R.strategy == "proposed_pred")].alarm_lead_s.dropna()
    fig, ax = plt.subplots(figsize=(4.8, 3.4)); ax.hist(pr, bins=15, color=COL["proposed_pred"])
    ax.set_xlabel("alarm lead time before controller failure [s]"); ax.set_ylabel("runs"); fig.tight_layout()
    fig.savefig(d / "figures" / "F4_predictor_lead_time.png", dpi=150); plt.close(fig)
    # F5: sensitivity
    if sens is not None:
        fig, ax = plt.subplots(figsize=(7, 3.8))
        for f, x in sens.groupby("fault"):
            ax.plot(x.wtag, 100 * x.valid_frac, "o-", label=f, ms=4)
        ax.set_ylabel("P0+P1 valid-output share after fault [%]"); ax.set_xlabel("score-weight set"); ax.legend(frameon=False, fontsize=8)
        fig.tight_layout(); fig.savefig(d / "figures" / "F5_weight_sensitivity.png", dpi=150); plt.close(fig)


def summary(d, T1, T2, F2, fr_, pred, sens):
    L = ["# Campaign summary (auto-generated from runs.csv / services.csv)\n",
         "All numbers come from simulation runs with the assumptions in config/*.yaml; not vehicle measurements.\n",
         "## Per fault and strategy\n", T1.round(3).to_markdown(index=False), "\n## Paired tests (Holm-adjusted over all tests)\n",
         T2.round(4).to_markdown(index=False), "\n## Seeds in which every affected service met its max. downtime (Fisher)\n", F2.round(4).to_markdown(index=False),
         "\n## Fault-free run: overhead and false positives\n", fr_.round(3).to_markdown(), "\n## Predictor (CTRL-PRE)\n", pd.Series(pred).round(3).to_markdown()]
    if sens is not None:
        L += ["\n## Weight sensitivity (proposed)\n", sens.round(4).to_markdown(index=False)]
    (d / "SUMMARY.md").write_text("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
