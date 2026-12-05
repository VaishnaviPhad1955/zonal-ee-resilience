"""Static dependency model and first-order failure-impact analysis (Phase 1).

This is an ANALYTIC preview derived only from the declared architecture and
service manifest.  It tells you which services depend on which resource and
what a fault class can possibly leave recoverable.  It is NOT a measurement:
Phase 2 measures the real effect by fault injection.
"""
from __future__ import annotations
import pandas as pd
from .config import Arch

FAULT_KINDS = ("app", "controller", "network", "power", "physical")


def dependency_matrix(A: Arch) -> pd.DataFrame:
    """One row per service; columns = resources it depends on (1 = depends)."""
    cols = []
    for z in A.zones:
        cols.append(f"compute:{z}")
    for z in A.zones:
        cols.append(f"io:{z}")
    cols += [f"net:{z}" for z in A.zones]
    pds = sorted({z.power_domain for z in A.zones.values()})
    cols += [f"power:{p}" for p in pds]
    M = pd.DataFrame(0, index=list(A.services), columns=cols)
    for s in A.services.values():
        home = A.zones[s.zone]
        M.loc[s.id, f"compute:{s.zone}"] = 1
        M.loc[s.id, f"net:{s.zone}"] = 1
        M.loc[s.id, f"power:{home.power_domain}"] = 1
        if s.io_zone:
            M.loc[s.id, f"io:{s.io_zone}"] = 1
            M.loc[s.id, f"power:{A.zones[s.io_zone].power_domain}"] = 1
    return M


def _zones_hit(A: Arch, kind: str, target: str):
    if kind == "power":
        return [z for z in A.zones.values() if z.power_domain == target]
    return [A.zones[target]]


def failure_impact(A: Arch, kind: str, target: str) -> pd.DataFrame:
    """Which services are affected by fault `kind` at `target` and what is recoverable.

    kind   : app (target = service id) | controller | network | physical (target = zone id)
             | power (target = power-domain id, may take several zones down)
    outcome: unaffected | relocate | relocate_alt_io | degrade_io_lost | local_fallback
             | shed_capacity | terminate_by_policy
    """
    rows = []
    if kind == "app":
        hit = {A.services[target].zone}
        dead_zones = set()
        failed_services = {target}
    else:
        zs = _zones_hit(A, kind, target)
        hit = {z.id for z in zs}
        dead_zones = hit if kind in ("controller", "power", "physical") else set()
        failed_services = {s.id for s in A.services.values() if s.zone in hit}

    # spare capacity of surviving zones (static nominal load)
    spare = {}
    for z in A.zones.values():
        if z.id in dead_zones:
            continue
        load_c = z.os_cpu_pct + sum(s.cpu_pct for s in A.services_in(z.id) if s.id not in failed_services)
        load_m = z.os_mem_pct + sum(s.mem_pct for s in A.services_in(z.id) if s.id not in failed_services)
        spare[z.id] = [z.cpu_limit_pct - load_c, z.mem_limit_pct - load_m]

    order = sorted(failed_services, key=lambda i: (A.services[i].prio, i))
    for sid in order:
        s = A.services[sid]
        outcome, reason, new_zone = None, "", ""
        if kind == "network":
            outcome, reason = "local_fallback", "zone isolated from central; no alternate route assumed"
        else:
            # I/O still reachable?
            if s.io_zone is None:
                io_ok, io_note = True, "no physical I/O"
            elif kind == "physical":
                io_ok, io_note = False, "I/O hardware in the damaged region"
            elif s.io_zone not in dead_zones:
                io_ok, io_note = True, "I/O zone still alive"
            elif s.io_alt_zone and s.io_alt_zone not in dead_zones:
                io_ok, io_note = True, f"dual-wired to {s.io_alt_zone}"
            else:
                io_ok, io_note = False, "I/O single-wired to the failed zone"
            if kind == "app":
                outcome, reason = "relocate", "software fault: restart or move the instance"
                new_zone = s.zone
            else:
                cands = [z for z in spare
                         if set(s.needs) <= set(A.zones[z].capabilities)
                         and spare[z][0] >= s.cpu_pct and spare[z][1] >= s.mem_pct]
                if not io_ok:
                    outcome, reason = "degrade_io_lost", io_note
                elif not cands:
                    outcome = "terminate_by_policy" if s.prio >= 3 else "shed_capacity"
                    reason = "no surviving zone has capability and spare capacity"
                else:
                    best = max(cands, key=lambda z: spare[z][0])
                    spare[best][0] -= s.cpu_pct
                    spare[best][1] -= s.mem_pct
                    new_zone = best
                    outcome = "relocate_alt_io" if (s.io_zone in dead_zones) else "relocate"
                    reason = io_note
        rows.append(dict(fault=f"{kind}:{target}", service=sid, priority=s.priority,
                         recoverability=s.recoverability, outcome=outcome, new_zone=new_zone,
                         reason=reason))
    return pd.DataFrame(rows)


def impact_table(A: Arch) -> pd.DataFrame:
    """All single-fault cases: every service, every zone x {controller, network, physical}, every power domain."""
    frames = []
    for sid in A.services:
        frames.append(failure_impact(A, "app", sid))
    for z in A.zones:
        for k in ("controller", "network", "physical"):
            frames.append(failure_impact(A, k, z))
    for p in sorted({z.power_domain for z in A.zones.values()}):
        frames.append(failure_impact(A, "power", p))
    return pd.concat(frames, ignore_index=True)


def impact_summary(T: pd.DataFrame) -> pd.DataFrame:
    g = T.groupby(["fault", "outcome"]).size().unstack(fill_value=0)
    g["affected"] = g.sum(axis=1)
    return g
