"""Phase 1: validate the specification, produce the dependency matrix, the static
failure-impact preview and the healthy baseline.  Run:  python3 scripts/run_phase1.py"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from zonal import config, model, baseline

PCOL = {"P0": "#c0392b", "P1": "#e67e22", "P2": "#d4ac0d", "P3": "#2e86c1", "P4": "#7f8c8d"}
OUT = Path(__file__).resolve().parents[1] / "results" / "phase1"


def fig_architecture(A):
    fig, ax = plt.subplots(figsize=(11, 8.4))
    ax.set_xlim(-3.7, 3.7); ax.set_ylim(-3.95, 3.3); ax.axis("off")
    ax.add_patch(FancyBboxPatch((-0.9, -0.3), 1.8, 0.6, boxstyle="round,pad=0.02", fc="#d6e6f5", ec="#1b4f72", lw=2))
    ax.text(0, 0, "Central vehicle computer\n(health monitor, reallocation,\ndegradation manager)", ha="center", va="center", fontsize=8)
    for z in A.zones.values():
        cx, cy = z.pos[0] * 1.95, z.pos[1] * 1.95
        ax.plot([0, cx], [0, cy], color="#1b4f72", lw=2.5, zorder=0)
        ax.add_patch(FancyBboxPatch((cx - 1.5, cy - 1.12), 3.0, 2.24, boxstyle="round,pad=0.02", fc="#f4f6f7", ec="#34495e", lw=2))
        ax.text(cx - 1.42, cy + 1.02, f"{z.id} - {z.name}   [{z.power_domain}]", fontsize=9, fontweight="bold", va="top")
        for i, s in enumerate(A.services_in(z.id)):
            y = cy + 0.62 - i * 0.30
            ax.add_patch(plt.Rectangle((cx - 1.42, y - 0.11), 0.16, 0.22, fc=PCOL[s.priority], ec="none"))
            per = f"{s.period_ms:g} ms" if s.period_ms else "event"
            ax.text(cx - 1.2, y, f"{s.id}  ({per}, class {s.recoverability})", fontsize=7.5, va="center")
    for i, (p, c) in enumerate(PCOL.items()):
        ax.add_patch(plt.Rectangle((-3.5 + i * 0.9, -3.85), 0.16, 0.2, fc=c, ec="none"))
        ax.text(-3.28 + i * 0.9, -3.75, p, fontsize=8, va="center")
    ax.text(-3.5, -3.4, "Class A software only | B dual-wired I/O | C single-wired I/O.   Shared power domains: FL+RL (PD1), FR+RR (PD2).",
            fontsize=7.5, va="center")
    ax.set_title("Four-zone reference architecture (prototype assumptions)", fontsize=11)
    fig.savefig(OUT / "architecture.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def fig_matrix(M):
    fig, ax = plt.subplots(figsize=(12, 5.8))
    ax.imshow(M.values, cmap="Blues", aspect="auto", vmin=0, vmax=1.4)
    ax.set_xticks(range(M.shape[1])); ax.set_xticklabels(M.columns, rotation=60, ha="right", fontsize=8)
    ax.set_yticks(range(M.shape[0])); ax.set_yticklabels(M.index, fontsize=8)
    ax.set_title("Service dependency matrix (1 = service depends on the resource)")
    fig.savefig(OUT / "dependency_matrix.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def fig_impact(S):
    keep = [f for f in S.index if f.split(":")[0] in ("controller", "network", "physical", "power")]
    S = S.loc[keep]
    cols = [c for c in S.columns if c != "affected"]
    cmap = {"relocate": "#27ae60", "relocate_alt_io": "#82e0aa", "degrade_io_lost": "#e67e22",
            "local_fallback": "#5dade2", "shed_capacity": "#c0392b", "terminate_by_policy": "#7f8c8d"}
    fig, ax = plt.subplots(figsize=(10, 4.8))
    bottom = np.zeros(len(S))
    for c in cols:
        ax.bar(range(len(S)), S[c].values, bottom=bottom, label=c, color=cmap.get(c, "#999"))
        bottom += S[c].values
    ax.set_xticks(range(len(S))); ax.set_xticklabels(S.index, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("services affected"); ax.legend(fontsize=8, ncol=2)
    ax.set_title("Static preview: what each fault class can leave recoverable (analytic, not measured)")
    fig.savefig(OUT / "static_impact_preview.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def fig_baseline(A, ts):
    fig, axs = plt.subplots(3, 1, figsize=(10, 7.5), sharex=True)
    col = {"FRONT": "#2e86c1", "REAR": "#27ae60", "DRIVER": "#e67e22", "PASSENGER": "#8e44ad"}
    for z in A.zones:
        axs[0].plot(ts.t_s, ts[f"{z}_cpu"], lw=0.8, color=col[z], label=z)
        axs[1].plot(ts.t_s, ts[f"{z}_mem"], lw=0.8, color=col[z])
        axs[2].plot(ts.t_s, ts[f"{z}_temp"], lw=0.8, color=col[z])
    for a, y in zip(axs, ("CPU [%]", "Memory [%]", "Temperature [degC]")):
        a.set_ylabel(y); a.grid(alpha=0.3)
    axs[0].legend(ncol=4, fontsize=8); axs[2].set_xlabel("time [s]")
    axs[0].set_title("Healthy baseline (no faults): zone resources")
    fig.savefig(OUT / "baseline_timeseries.png", dpi=150, bbox_inches="tight"); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--minutes", type=float, default=10.0)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    A = config.load()
    print(f"specification valid: {len(A.zones)} zones, {len(A.services)} services")

    M = model.dependency_matrix(A); M.to_csv(OUT / "dependency_matrix.csv")
    svc = pd.DataFrame([vars(s) | {"recoverability": s.recoverability} for s in A.services.values()])
    svc.to_csv(OUT / "service_manifest_resolved.csv", index=False)
    T = model.impact_table(A); T.to_csv(OUT / "static_impact_all_cases.csv", index=False)
    S = model.impact_summary(T); S.to_csv(OUT / "static_impact_summary.csv")
    ts, zs, ss = baseline.run_baseline(A, a.minutes, seed=a.seed)
    ts.to_csv(OUT / "baseline_zone_timeseries.csv", index=False)
    zs.to_csv(OUT / "baseline_zone_summary.csv", index=False)
    ss.to_csv(OUT / "baseline_service_summary.csv", index=False)
    fig_architecture(A); fig_matrix(M); fig_impact(S); fig_baseline(A, ts)

    print("\nStatic impact preview (analytic):")
    print(S.loc[[i for i in S.index if i.split(":")[0] != "app"]].to_string())
    print("\nHealthy baseline, zone summary:")
    print(zs.pivot(index="zone", columns="metric", values="mean").round(2).to_string())
    print("\nHealthy baseline, deadline-miss ratio (all services):",
          float(np.nanmax(ss.deadline_miss_ratio.values)))
    print(f"\nfiles written to {OUT}")


if __name__ == "__main__":
    main()
