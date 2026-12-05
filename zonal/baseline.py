"""Healthy baseline: zone resources, network health and service timing without faults."""
from __future__ import annotations
import numpy as np
import pandas as pd
from .config import Arch


def _bursts(rng, n, dt, p):
    t = np.arange(n) * dt
    out = np.zeros(n)
    t0 = 0.0
    while True:
        t0 += rng.exponential(1.0 / p["rate_per_s"])
        if t0 > n * dt:
            break
        amp = rng.uniform(*p["amp_pct"])
        dur = rng.uniform(*p["dur_s"])
        prof = (np.clip((t - t0) / p["rise_s"], 0, 1)
                * np.clip(1 - (t - t0 - p["rise_s"] - dur) / p["fall_s"], 0, 1))
        out = np.maximum(out, amp * prof)
    return out


def run_baseline(A: Arch, minutes: float = 10.0, dt: float = 0.1, seed: int = 1):
    """Return (zone_timeseries DataFrame, zone_summary, service_summary)."""
    rng = np.random.default_rng(seed)
    n = int(minutes * 60 / dt)
    t = np.arange(n) * dt
    net = A.raw["network"]
    d = A.raw["zone_defaults"]
    ts = {"t_s": t}
    zsum, cpu_by_zone = [], {}
    for z in A.zones.values():
        svcs = A.services_in(z.id)
        cpu0 = z.os_cpu_pct + sum(s.cpu_pct for s in svcs)
        mem0 = z.os_mem_pct + sum(s.mem_pct for s in svcs)
        cpu = np.clip(cpu0 + _bursts(rng, n, dt, d["burst"]) + rng.normal(0, d["cpu_noise_sigma"], n), 0, 100)
        mem = np.clip(mem0 + rng.normal(0, d["mem_noise_sigma"], n), 0, 100)
        temp = np.empty(n)
        T = z.ambient_c + z.thermal_k * cpu0
        for i in range(n):                       # first-order thermal lag
            T += dt / z.thermal_tau_s * (z.ambient_c + z.thermal_k * cpu[i] - T)
            temp[i] = T
        temp += rng.normal(0, d["temp_noise_sigma"], n)
        rtt = np.maximum(net["base_rtt_ms"] + rng.normal(0, net["rtt_noise_ms"], n), 0)
        hbj = np.abs(rng.normal(0, net["heartbeat_jitter_ms"], n)) + 0.4   # inter-arrival jitter incl. floor
        for name, v in (("cpu", cpu), ("mem", mem), ("temp", temp), ("rtt", rtt), ("hbj", hbj)):
            ts[f"{z.id}_{name}"] = v
        cpu_by_zone[z.id] = cpu
        for name, v, unit in (("CPU", cpu, "%"), ("MEM", mem, "%"), ("TEMP", temp, "degC"),
                              ("RTT", rtt, "ms"), ("HB jitter", hbj, "ms")):
            zsum.append(dict(zone=z.id, metric=name, unit=unit, mean=v.mean(), std=v.std(),
                             p95=np.percentile(v, 95), p99=np.percentile(v, 99), max=v.max()))
    ts = pd.DataFrame(ts)

    # service jobs: response = execution (WCET-based, load-inflated) + scheduling delay
    ssum = []
    for s in A.services.values():
        if s.period_ms <= 0:                                  # event based: no periodic jobs
            ssum.append(dict(service=s.id, zone=s.zone, priority=s.priority, period_ms=0, jobs=0,
                             resp_mean_ms=np.nan, resp_p99_ms=np.nan, jitter_std_ms=np.nan, deadline_miss_ratio=np.nan))
            continue
        jobs = int(minutes * 60 * 1000 / s.period_ms)
        tj = (np.arange(jobs) * s.period_ms / 1000.0)
        cpu_at = np.interp(tj, t, cpu_by_zone[s.zone])
        exec_ms = s.wcet_ms * (0.6 + 0.4 * np.abs(rng.normal(0, 0.5, jobs)).clip(0, 1)) \
                  * (1 + 0.5 * np.clip(cpu_at - 60, 0, None) / 40)
        sched_ms = rng.exponential(0.05 * s.wcet_ms, jobs)
        resp = exec_ms + sched_ms
        ssum.append(dict(service=s.id, zone=s.zone, priority=s.priority, period_ms=s.period_ms, jobs=jobs,
                         resp_mean_ms=resp.mean(), resp_p99_ms=np.percentile(resp, 99),
                         jitter_std_ms=resp.std(), deadline_miss_ratio=float((resp > s.deadline_ms).mean())))
    return ts, pd.DataFrame(zsum), pd.DataFrame(ssum)
