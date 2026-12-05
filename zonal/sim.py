"""Discrete-time simulation of the four-zone architecture with fault injection and recovery.

Strategies
----------
none           no recovery: failed services stay unavailable (physical reboot only)
conventional   same-node restart for application faults, fixed partner backup for zone loss
               (no capacity / I/O feasibility check, no degradation, no classification)
proposed       health monitoring + F1..F6 classification + recovery-feasibility check +
               criticality-aware target selection + controlled degradation + verification
proposed_pred  proposed + trend-based early warning (predictor)

Time base: dt = 10 ms (outage accounting, hot-standby watchdog); the central monitor and the
predictor run every 100 ms.  Output validity of every service is recorded at every step.

Every number comes from config/*.yaml and is an experimental assumption.
"""
from __future__ import annotations
import math
import numpy as np

NONE, FULL, DEG, POL, IMP = 0, 1, 2, 3, 4          # output state codes
CVC = -1                                           # host index of the central computer
STRATS = ("none", "conventional", "proposed", "proposed_pred")
PARTNER = {
    "FRONT": "REAR",
    "REAR": "FRONT",
    "DRIVER": "PASSENGER",
    "PASSENGER": "DRIVER",
    "FL": "FR",
    "FR": "FL",
    "RL": "RR",
    "RR": "RL",
}


def lognorm(mean, cv, z):
    s = math.sqrt(math.log(1 + cv * cv))
    return math.exp(math.log(mean) - s * s / 2 + s * z)


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


class Svc:
    def __init__(self, cfg, hi):
        self.cfg = cfg
        self.id = cfg.id
        self.home = hi
        self.host = hi
        self.proc = "RUN"            # RUN | CRASHED | HUNG | HOSTDOWN | STOPPED
        self.mode = "FULL"           # FULL | DEG
        self.policy = None           # None | SUSPENDED | TERMINATED
        self.fail_t = None           # exact time the current instance stopped
        self.plan = None             # dict(target, ready, mode, type, trigger)
        self.glitch_until = -1.0
        self.sb_zone = None          # standby zone index (or own zone = same-zone standby)
        self.sb_ready = False
        self.sb_type = "none"
        self.reprotect_at = None
        self.io_failed = False
        self.io_fail_t = None
        self.declared = False        # failure already acted on
        self.sync_phase = 0.0
        self.pmiss = 0.0
        self.prio = cfg.prio
        self.pending_fb = None


class Sim:
    def __init__(self, A, fault, strategy, seed, P, weights=None):
        assert strategy in STRATS
        self.A, self.F, self.P, self.strat, self.seed = A, fault, P, strategy, seed
        self.proposed = strategy in ("proposed", "proposed_pred")
        self.conv = strategy == "conventional"
        self.pred_on = strategy == "proposed_pred"
        self.monitor_on = strategy != "none"
        sp = P["sim"]
        self.dt = sp["dt_s"]; self.tick_n = int(round(sp["tick_s"] / self.dt))
        self.n = int(round(sp["duration_s"] / self.dt))
        self.zids = list(A.zones); self.nz = len(self.zids); self.zi = {z: i for i, z in enumerate(self.zids)}
        self.sids = list(A.services); self.ns = len(self.sids)
        self.W = weights or P["score_weights"]
        env = np.random.default_rng(seed)               # environment: identical for all strategies
        nt = self.n // self.tick_n + 3
        d = A.raw["zone_defaults"]
        self.nz_cpu = env.normal(0, d["cpu_noise_sigma"], (nt, self.nz))
        self.nz_mem = env.normal(0, d["mem_noise_sigma"], (nt, self.nz))
        self.nz_tmp = env.normal(0, d["temp_noise_sigma"], (nt, self.nz))
        self.nz_rtt = env.normal(0, A.raw["network"]["rtt_noise_ms"], (nt, self.nz))
        self.burst = np.zeros((nt, self.nz))
        tt = np.arange(nt) * sp["tick_s"]
        b = d["burst"]
        for z in range(self.nz):
            t0 = 0.0
            while True:
                t0 += env.exponential(1 / b["rate_per_s"])
                if t0 > nt * sp["tick_s"]:
                    break
                amp = env.uniform(*b["amp_pct"]); dur = env.uniform(*b["dur_s"])
                prof = np.clip((tt - t0) / b["rise_s"], 0, 1) * np.clip(1 - (tt - t0 - b["rise_s"] - dur) / b["fall_s"], 0, 1)
                self.burst[:, z] = np.maximum(self.burst[:, z], amp * prof)
        self.dz = env.standard_normal((self.ns + self.nz, 400)); self.dc = [0] * (self.ns + self.nz)
        self.sync_ph = env.random(self.ns)
        self._resolve_fault(env)

        # ---- state ----------------------------------------------------------------------
        self.S = [Svc(A.services[s], self.zi[A.services[s].zone]) for s in self.sids]
        self.by_id = {s.id: s for s in self.S}
        for k, s in enumerate(self.S):
            s.sync_phase = self.sync_ph[k]
        self.alive = [True] * self.nz
        self.phys = [False] * self.nz
        self.link_down = [False] * self.nz
        self.die_at = [math.inf] * self.nz
        self.revive_at = [math.inf] * self.nz
        self.zone_up_since = [0.0] * self.nz
        self.Tbase = [A.zones[z].ambient_c + A.zones[z].thermal_k * (A.zones[z].os_cpu_pct + sum(s.cpu_pct for s in A.services_in(z)))
                      for z in self.zids]
        self.meas = np.zeros((self.nz, 5))            # cpu mem temp rtt loss  (held when zone dead)
        self.cpu_dem = [0.0] * self.nz; self.mem_dem = [0.0] * self.nz
        self.cpu_ovh = [0.0] * self.nz; self.mem_ovh = [0.0] * self.nz
        self.sync_mbps = [0.0] * self.nz
        self.extra = np.zeros((self.nz, 6))           # cpu mem delay_ms jitter_ms loss temp_progress
        # monitor
        self.hb_miss = [0] * self.nz; self.hb_ok = [100] * self.nz
        self.decl_lost = [False] * self.nz; self.can_dead = [False] * self.nz
        self.cnt_cpu = [0] * self.nz; self.cnt_mem = [0] * self.nz; self.cnt_net = [0] * self.nz
        self.ok_ticks = [0] * self.nz
        self.f2 = [False] * self.nz; self.f3 = [False] * self.nz
        self.healthy_since = [0.0] * self.nz
        self.oom_next = [0.0] * self.nz
        self.first_detect = None; self.first_class = None
        self.declared_log = []                         # (t, text)
        # predictor
        pp = P["predictor"]
        self.pema = np.zeros((self.nz, 4)); self.pbuf = np.zeros((self.nz, 4, pp["W"]))
        self.pcnt = np.zeros((self.nz, 4), int); self.holdoff = [0.0] * self.nz
        self.alarm = [False] * self.nz; self.alarm_t = [None] * self.nz; self.clr_cnt = [0] * self.nz
        w = np.arange(pp["W"]); self.pw = (w - w.mean()) / ((w - w.mean()) ** 2).sum()
        ws = np.arange(pp["Ws"]); self.pws = (ws - ws.mean()) / ((ws - ws.mean()) ** 2).sum()
        self.load_prev = [0.0] * self.nz
        # logs / counters
        self.codes = np.zeros((self.ns, self.n), np.int8)
        self.miss_jobs = np.zeros(self.ns); self.tot_jobs = np.zeros(self.ns)
        self.log = []
        self.cnt = dict(migrations=0, failed_migrations=0, shed=0, resumed=0, false_failovers=0,
                        false_declarations=0, oom_kills=0, proactive=0)
        self.state_age = []                            # (service, age_s)
        self.tick_rec = []                             # (t, cpu*4, mem*4, temp*4, rtt*4)
        self.util_sum = np.zeros((self.nz, 2)); self.util_n = 0
        self._init_standbys()

    # ------------------------------------------------------------------ set-up helpers --
    def _resolve_fault(self, env):
        f = self.F; sp = self.P["sim"]
        self.kind = f["kind"]
        self.t0 = sp["fault_start_s"] + env.uniform(-sp["fault_start_jitter_s"], sp["fault_start_jitter_s"])
        self.dur = f.get("duration_s")
        self.t1 = math.inf if self.dur is None else self.t0 + self.dur
        self.fp = f.get("params", {}) or {}
        tg = f.get("target", {}) or {}
        zone = self.zids[int(env.integers(self.nz))]
        pds = sorted({z.power_domain for z in self.A.zones.values()})
        pd = pds[int(env.integers(len(pds)))]
        self.f_zone = None; self.f_zones = []; self.f_svc = None
        if "service_role" in tg:
            self.f_zone = self.zi[zone]; self.f_svc = f"{tg['service_role']}_{zone.lower()}"
            self.f_zones = [self.f_zone]
        elif "zone" in tg:
            self.f_zone = self.zi[zone]; self.f_zones = [self.f_zone]
        elif "power_domain" in tg:
            self.f_zones = [self.zi[z.id] for z in self.A.zones.values() if z.power_domain == pd]
            self.f_zone = self.f_zones[0]
        self.zone_draw = [float(env.standard_normal()) for _ in range(self.nz)]

    def _draw(self, key, spec):
        k = key
        z = self.dz[k, self.dc[k] % 400]; self.dc[k] += 1
        return lognorm(spec["mean"], spec["cv"], z)

    def _init_standbys(self):
        A, P = self.A, self.P
        for s in self.S:
            s.sb_type = s.cfg.backup if self.monitor_on else "none"
            if s.sb_type in ("hot", "warm"):
                if self.conv:
                    s.sb_zone = self.zi[PARTNER[self.zids[s.home]]]
                else:                                    # proposed: feasibility-aware placement
                    if s.cfg.io_zone is None:
                        s.sb_zone = None
                    elif s.cfg.io_alt_zone:
                        s.sb_zone = self.zi[s.cfg.io_alt_zone]          # other end of the dual wiring
                    else:
                        s.sb_zone = s.home                              # I/O-bound: same-zone process standby
                s.sb_ready = s.sb_zone is not None
        self.alarm_ok = True

    # -------------------------------------------------------------------------- helpers --
    def zname(self, i):
        return "CVC" if i == CVC else self.zids[i]

    def _log(self, t, msg):
        self.log.append((round(t, 3), msg))

    def gateways(self, s):
        """zones through which s can reach its physical I/O (None = no I/O needed)."""
        c = s.cfg
        if c.io_zone is None:
            return None
        if s.io_failed:
            return []
        out = []
        for zname in (c.io_zone, c.io_alt_zone):
            if zname:
                g = self.zi[zname]
                if self.alive[g] and not self.phys[g]:
                    out.append(g)
        return out

    def io_ok(self, s, host):
        g = self.gateways(s)
        if g is None:
            return True
        if host == CVC:
            return any(not self.link_down[x] for x in g)
        return any((x == host) or (not self.link_down[x] and not self.link_down[host]) for x in g)

    def out_code(self, s, t):
        if s.proc == "STOPPED":
            return POL
        if s.proc != "RUN" or t < s.glitch_until:
            return NONE
        h = s.host
        if h != CVC and not self.alive[h]:
            return NONE
        if s.mode == "DEG":
            return DEG
        if h != CVC and self.link_down[h]:
            return NONE
        if not self.io_ok(s, h):
            return NONE
        return IMP if s.pmiss > 0.5 else FULL

    # --------------------------------------------------------------------------- events --
    def _events(self, t):
        k = self.kind
        if k == "none":
            return
        if k in ("svc_crash", "svc_hang") and t >= self.t0 and not getattr(self, "_fired", False):
            self._fired = True
            s = self.by_id[self.f_svc]
            if s.proc == "RUN":
                s.proc = "CRASHED" if k == "svc_crash" else "HUNG"; s.fail_t = self.t0
                self._log(t, f"FAULT {self.F['id']}: {s.id} {s.proc}")
        if k == "io_loss" and t >= self.t0 and not getattr(self, "_fired", False):
            self._fired = True
            s = self.by_id[self.f_svc]; s.io_failed = True; s.io_fail_t = self.t0
            self._log(t, f"FAULT {self.F['id']}: I/O of {s.id} lost")
        if k in ("ctrl_fail", "phys_damage", "ctrl_fail_pre", "power_int") and not getattr(self, "_zset", False):
            self._zset = True
            for z in self.f_zones:
                if k == "ctrl_fail_pre":
                    self.die_at[z] = self.t0 + self.fp["ramp_s"]
                else:
                    self.die_at[z] = self.t0
                if k == "power_int":
                    self.revive_at[z] = self.t1 + self._draw(self.ns + z, self.P["timing"]["zone_boot"])
        for z in range(self.nz):
            if self.alive[z] and t >= self.die_at[z]:
                self._zone_die(z, t)
            elif (not self.alive[z]) and t >= self.revive_at[z]:
                self._zone_revive(z, t)
        if k == "link_down":
            for z in self.f_zones:
                self.link_down[z] = self.t0 <= t < self.t1

    def _zone_die(self, z, t):
        self.alive[z] = False
        if self.kind == "phys_damage":
            self.phys[z] = True
        self._log(t, f"FAULT {self.F['id']}: zone {self.zids[z]} DOWN")
        for s in self.S:
            if s.host == z and s.proc in ("RUN",) and s.plan is None or (s.host == z and s.proc == "RUN"):
                s.proc = "HOSTDOWN"; s.fail_t = self.die_at[z] if self.die_at[z] > 0 else t
            if s.sb_zone == z and s.sb_zone != s.home or (s.sb_zone == z and s.home == z):
                s.sb_ready = False
            if s.plan and s.plan["target"] == z:
                pass

    def _zone_revive(self, z, t):
        self.alive[z] = True; self.revive_at[z] = math.inf; self.die_at[z] = math.inf
        self.zone_up_since[z] = t
        self._log(t, f"zone {self.zids[z]} rebooted")
        for s in self.S:
            if s.host == z and s.proc == "HOSTDOWN" and s.plan is None and s.policy is None:
                self._plan(s, t, z, t + self._draw(self.zi_s(s), self.P["timing"]["restart_same_node"]), "FULL", "autostart")
                s.declared = True
            if s.sb_zone == z and s.sb_type in ("hot", "warm") and not s.sb_ready and s.host != z:
                s.reprotect_at = t + (self.P["timing"]["setup_hot_s"] if s.sb_type == "hot" else self.P["timing"]["setup_warm_s"])

    def zi_s(self, s):
        return self.sids.index(s.id)

    # ----------------------------------------------------------------------------- plan --
    def _plan(self, s, t, target, ready, mode, kind):
        s.plan = dict(target=target, ready=ready, mode=mode, kind=kind, trigger=t)
        self._log(t, f"{kind}: {s.id} {self.zname(s.host)} -> {self.zname(target)} (ready +{ready - t:.3f} s, mode {mode})")

    def _progress(self, t):
        for s in self.S:
            p = s.plan
            if p is None or t < p["ready"]:
                continue
            tg = p["target"]
            if tg != CVC and not self.alive[tg]:
                self.cnt["failed_migrations"] += 1
                self._log(t, f"{s.id}: plan to {self.zname(tg)} FAILED (target down)")
                s.plan = None; s.declared = False
                continue
            moved = tg != s.host
            src_dead = s.proc in ("CRASHED", "HUNG", "HOSTDOWN")
            if p["kind"] != "policy":
                if src_dead and s.cfg.stateful:
                    if self.strat == "none" or (s.sb_type == "none" and p["kind"] not in ("promote_hot", "promote_warm")):
                        age = self.P["state_horizon_s"] if (s.sb_type == "none" or not s.sb_ready) else 0.0
                    else:
                        iv = self.P["standby"][s.sb_type if s.sb_type != "none" else "cold"]["sync_s"]
                        age = min(((s.fail_t or t) - s.sync_phase * iv) % iv, self.P["state_horizon_s"]) if s.sb_ready or p["kind"] in ("autostart", "restart") else self.P["state_horizon_s"]
                    self.state_age.append((s.id, age))
                if not src_dead and moved:
                    s.glitch_until = t + self.P["timing"]["cutover_s"]
                if moved and p["kind"] in ("relocate", "promote_hot", "promote_warm", "failback", "proactive"):
                    self.cnt["migrations"] += 1
                s.host = tg; s.proc = "RUN"; s.mode = p["mode"]; s.fail_t = None; s.policy = None
                s.declared = False
                if p["kind"].startswith("promote") and s.sb_zone == tg:
                    s.sb_ready = False
                    if s.sb_type in ("hot", "warm"):
                        s.reprotect_at = t + (self.P["timing"]["setup_hot_s"] if s.sb_type == "hot" else self.P["timing"]["setup_warm_s"])
                if p["kind"] == "proactive":
                    self.cnt["proactive"] += 1
            else:
                s.proc = "STOPPED"; s.policy = p["mode"]
            self._log(t, f"{s.id}: {p['kind']} complete -> {self.zname(s.host)} mode {s.mode if s.proc != 'STOPPED' else s.policy}")
            s.plan = None

    # ------------------------------------------------------------------------- plant ----
    def _plant(self, ti, t):
        P, A = self.P, self.A
        net = A.raw["network"]; d = A.raw["zone_defaults"]
        self.extra[:] = 0
        k = self.kind
        if k in ("cpu_overload", "mem_pressure") and self.t0 <= t < self.t1:
            f = min(1.0, (t - self.t0) / max(self.fp["ramp_s"], 1e-9))
            z = self.f_zone
            if k == "cpu_overload": self.extra[z, 0] = f * self.fp["extra_cpu_pct"]
            else:                    self.extra[z, 1] = f * self.fp["extra_mem_pct"]
        if k in ("net_delay", "net_loss") and self.t0 <= t < self.t1:
            z = self.f_zone
            if k == "net_delay":
                self.extra[z, 2] = self.fp["delay_ms"]; self.extra[z, 3] = self.fp["jitter_ms"]
            else:
                self.extra[z, 4] = self.fp["loss"]
        if k == "net_delay" or k == "net_loss":
            pass
        if k == "ctrl_fail_pre" and self.t0 <= t < self.die_at[self.f_zone]:
            self.extra[self.f_zone, 5] = ((t - self.t0) / self.fp["ramp_s"]) ** self.fp["gamma"]
        for z in range(self.nz):
            zc = A.zones[self.zids[z]]
            cpu = zc.os_cpu_pct; mem = zc.os_mem_pct; co = 0.0; mo = 0.0; mb = 0.0
            cpu += P["agent_cpu_pct"][self.strat]
            for s in self.S:
                c = s.cfg
                if s.host == z and s.proc == "RUN":
                    cpu += c.cpu_pct; mem += c.mem_pct
                if s.sb_ready and s.sb_zone == z and s.sb_type in ("hot", "warm") and self.alive[z]:
                    fp = P["standby"][s.sb_type]
                    co += fp["cpu"] * c.cpu_pct; mo += fp["mem"] * c.mem_pct
                    if s.host != CVC and s.host != z or s.sb_zone != s.host:
                        mb += c.state_kb / fp["sync_s"] * 8 / 1000.0 if fp["sync_s"] > 0.05 else c.state_kb / 0.1 * 8 / 1000.0
                if s.host == CVC:
                    pass
            self.cpu_ovh[z] = co; self.mem_ovh[z] = mo; self.sync_mbps[z] = mb
            if self.alive[z]:
                cpu_dem = cpu + co + self.burst[ti, z] + self.extra[z, 0]
                mem_dem = mem + mo + self.extra[z, 1]
                self.cpu_dem[z] = cpu_dem; self.mem_dem[z] = mem_dem
                cu = min(100.0, cpu_dem)
                self.Tbase[z] += self.dt * self.tick_n / zc.thermal_tau_s * (zc.ambient_c + zc.thermal_k * cu - self.Tbase[z])
                temp = self.Tbase[z] + self.extra[z, 5] * (P["predictor"]["fail_level"]["temp"] - self.Tbase[z])
                rtt = net["base_rtt_ms"] + net["rtt_per_mbps_ms"] * mb + self.extra[z, 2]
                self.meas[z] = [min(100.0, cu + self.nz_cpu[ti, z]), min(100.0, mem_dem + self.nz_mem[ti, z]),
                                temp + self.nz_tmp[ti, z], max(rtt + self.nz_rtt[ti, z], 0.0), self.extra[z, 4]]
        # per-service miss probability (resources + network)
        mm = P["miss_model"]
        for s in self.S:
            c = s.cfg; h = s.host
            if h == CVC or not self.alive[h]:
                s.pmiss = 0.0; continue
            pc = min(1.0, max(0.0, (self.cpu_dem[h] - mm["cpu_lo_pct"]) / (mm["cpu_hi_pct"] - mm["cpu_lo_pct"])))
            pm = min(1.0, max(0.0, (self.mem_dem[h] - mm["mem_lo_pct"]) / (mm["mem_hi_pct"] - mm["mem_lo_pct"])))
            pn = 0.0
            if s.mode == "FULL" and c.period_ms > 0:
                base_one_way = net["base_rtt_ms"] / 2 + self.extra[h, 2]
                jit = max(self.extra[h, 3], 1e-6)
                late = 1 - _phi((c.deadline_ms - c.wcet_ms - base_one_way) / jit) if self.extra[h, 2] > 0 else 0.0
                pn = 1 - (1 - late) * (1 - self.extra[h, 4])
            s.pmiss = 1 - (1 - pc) * (1 - pm) * (1 - pn)
        # OOM killer (no strategy can prevent it once memory demand reaches 100 %)
        for z in range(self.nz):
            if self.alive[z] and self.mem_dem[z] >= 100.0 and t >= self.oom_next[z]:
                cand = [s for s in self.S if s.host == z and s.proc == "RUN"]
                if cand:
                    v = max(cand, key=lambda s: s.cfg.mem_pct)
                    v.proc = "CRASHED"; v.fail_t = t; self.cnt["oom_kills"] += 1
                    self._log(t, f"OOM killer stops {v.id} on {self.zids[z]}")
                self.oom_next[z] = t + mm["oom_period_s"]
        self.util_sum[:, 0] += [min(100.0, c) for c in self.cpu_dem]; self.util_sum[:, 1] += [min(100.0, m) for m in self.mem_dem]
        self.util_n += 1
        if ti % 5 == 0:
            self.tick_rec.append((t, *self.meas[:, 0], *self.meas[:, 1], *self.meas[:, 2], *self.meas[:, 3]))

    # ------------------------------------------------------------------------ monitor ---
    def _monitor(self, ti, t):
        if not self.monitor_on:
            return
        dp, P = self.P["detect"], self.P
        N = dp["central_hb_miss"]
        for z in range(self.nz):
            bad = (not self.alive[z]) or self.link_down[z]
            if bad:
                self.hb_miss[z] += 1; self.hb_ok[z] = 0
            else:
                self.hb_miss[z] = 0; self.hb_ok[z] += 1
            self.can_dead[z] = (not self.alive[z]) and self.hb_miss[z] >= N
            nreq = 1 if (self.alarm[z] and self.pred_on) else N
            if not self.decl_lost[z] and self.hb_miss[z] >= nreq:
                self.decl_lost[z] = True; self._detected(t, f"zone {self.zids[z]} heartbeat lost")
                if self.t0 - 0.5 > t or (self.kind == "none") or t < self.t0 - 0.2:
                    self.cnt["false_declarations"] += 1
            elif self.decl_lost[z] and self.hb_ok[z] >= dp["recover_ok_ticks"]:
                self.decl_lost[z] = False; self.healthy_since[z] = t
                self._log(t, f"zone {self.zids[z]} heartbeat restored")
        if self.proposed:
            sus = int(round(dp["sustain_s"] / P["sim"]["tick_s"]))
            for z in range(self.nz):
                if not self.alive[z]:
                    continue
                cpu, mem, _, rtt, loss = self.meas[z]
                self.cnt_cpu[z] = self.cnt_cpu[z] + 1 if cpu > dp["cpu_shed_pct"] else 0
                self.cnt_mem[z] = self.cnt_mem[z] + 1 if mem > dp["mem_shed_pct"] else 0
                self.cnt_net[z] = self.cnt_net[z] + 1 if (rtt > dp["rtt_thr_ms"] or loss > dp["loss_thr"]) else 0
                if (self.cnt_cpu[z] >= sus or self.cnt_mem[z] >= sus) and not self.f2[z]:
                    self.f2[z] = True; self._detected(t, f"F2 resource degradation on {self.zids[z]}")
                if self.cnt_net[z] >= sus and not self.f3[z]:
                    self.f3[z] = True; self._detected(t, f"F3 network degradation on {self.zids[z]}")
                if self.cnt_net[z] == 0 and self.f3[z] and not self.link_down[z]:
                    self.ok_ticks[z] += 1
                else:
                    self.ok_ticks[z] = 0 if self.cnt_net[z] > 0 else self.ok_ticks[z]

    def _detected(self, t, text):
        if self.first_detect is None and t >= self.t0 - 0.2:
            self.first_detect = t; self.first_class = text
        self._log(t, "DETECT " + text)

    def _track_health(self, t):
        dp = self.P["detect"]; ft = self.P["predictor"]["fail_level"]["temp"]
        for z in range(self.nz):
            bad = ((not self.alive[z]) or self.decl_lost[z] or self.f2[z] or self.f3[z] or self.alarm[z] or self.link_down[z]
                   or self.cpu_dem[z] > dp["cpu_clear_pct"] or self.mem_dem[z] > dp["mem_clear_pct"] or self.meas[z, 2] > ft - 15
                   or self.meas[z, 3] > dp["rtt_thr_ms"] or self.meas[z, 4] > dp["loss_thr"])
            if bad:
                self.healthy_since[z] = t

    # ----------------------------------------------------------------------- predictor ---
    def _predict(self, ti, t):
        if not self.pred_on:
            return
        pp = self.P["predictor"]; fl = pp["fail_level"]; ms = pp["min_slope"]
        x = np.array([[self.meas[z, 2], self.meas[z, 0], self.meas[z, 1], self.meas[z, 3]] for z in range(self.nz)])
        lim = np.array([fl["temp"], fl["cpu"], fl["mem"], fl["rtt"]])
        msl = np.array([ms["temp"], ms["cpu"], ms["mem"], ms["rtt"]])
        tick = self.P["sim"]["tick_s"]
        if ti == 0:
            self.pema = x.copy(); self.pbuf = np.repeat(x[:, :, None], pp["W"], axis=2)
        else:
            self.pema = pp["alpha"] * x + (1 - pp["alpha"]) * self.pema
            self.pbuf = np.concatenate([self.pbuf[:, :, 1:], self.pema[:, :, None]], axis=2)
        for z in range(self.nz):
            if t < self.holdoff[z]:
                self.pbuf[z, :, :] = self.pema[z, :, None]
        sl = (self.pbuf @ self.pw) / tick
        ss = (self.pbuf[:, :, -pp["Ws"]:] @ self.pws) / tick
        up = (sl > msl) & (ss > np.maximum(msl, pp["keep"] * sl))
        ttf = np.where(up, np.maximum(lim - self.pema, 0) / np.where(sl > 0, sl, 1), np.inf)
        cond = ttf <= pp["horizon_s"]
        self.pcnt = np.where(cond, self.pcnt + 1, 0)
        for z in range(self.nz):
            if not self.alive[z]:
                continue
            al = bool((self.pcnt[z] >= pp["confirm_ticks"]).any())
            self.clr_cnt[z] = 0 if (al or self.pcnt[z].max() > 0) else self.clr_cnt[z] + 1
            if al and not self.alarm[z]:
                self.alarm[z] = True
                if self.alarm_t[z] is None: self.alarm_t[z] = t
                self._detected(t, f"PREDICTION alarm zone {self.zids[z]} (min TTF {ttf[z].min():.1f} s)")
                self._proactive(z, t)
            elif self.alarm[z] and self.clr_cnt[z] >= int(round(self.P["timing"]["failback_hold_s"] / tick)):
                self.alarm[z] = False

    def _proactive(self, z, t):
        """move relocatable services away from a zone that is predicted to fail"""
        for s in sorted([q for q in self.S if q.host == z and q.plan is None and q.proc == "RUN"], key=lambda q: q.prio):
            if s.cfg.recoverability == "C":                 # single-wired I/O: migration cannot keep the I/O
                continue
            tg = self._best_target(s, exclude={z}, need_image=True)
            if tg is None:
                continue
            kind = "proactive"
            if s.sb_zone == tg and s.sb_ready:
                rd = t + self.P["timing"]["classify_delay_s"] + (self.P["timing"]["hot_switch_s"] if s.sb_type == "hot" else self._draw(self.zi_s(s), self.P["timing"]["warm_promote"]))
            else:
                rd = t + self.P["timing"]["classify_delay_s"] + self._draw(self.zi_s(s), self.P["timing"]["cold_start_other"])
            self._plan(s, t, tg, rd, "FULL", kind)
            self.holdoff[tg] = t + self.P["predictor"]["holdoff_s"]; self.holdoff[z] = self.holdoff[tg]

    # ---------------------------------------------------------------- target selection ---
    def _health(self, z):
        cpu, mem, temp, rtt, _ = self.meas[z]
        r = [min(max((cpu - 50) / 40, 0), 1), min(max((mem - 50) / 40, 0), 1),
             min(max((temp - 70) / 25, 0), 1), min(max((rtt - 1) / 7, 0), 1)]
        return 1 - (0.3 * r[0] + 0.3 * r[1] + 0.2 * r[2] + 0.2 * r[3])

    def _commit(self, z):
        c = m = 0.0
        for s in self.S:
            if s.plan and s.plan["target"] == z and s.host != z:
                c += s.cfg.cpu_pct; m += s.cfg.mem_pct
        return c, m

    def _feasible(self, s, z, exclude):
        c = s.cfg; zc = self.A.zones[self.zids[z]]
        if z in exclude or not self.alive[z] or self.decl_lost[z] or self.alarm[z]:
            return False
        if not set(c.needs) <= set(zc.capabilities):
            return False
        cc, mc = self._commit(z)
        if self.meas[z, 0] + cc + c.cpu_pct > zc.cpu_limit_pct or self.meas[z, 1] + mc + c.mem_pct > zc.mem_limit_pct:
            return False
        if c.period_ms > 0 and c.wcet_ms + self.meas[z, 3] > c.deadline_ms:
            return False
        g = self.gateways(s)
        if g is not None and not any((x == z) or (not self.link_down[x] and not self.link_down[z]) for x in g):
            return False
        if self.link_down[z]:
            return False
        return True

    def _score(self, s, z):
        c = s.cfg; zc = self.A.zones[self.zids[z]]; w = self.W
        cc, mc = self._commit(z)
        head = max(0.0, (zc.cpu_limit_pct - (self.meas[z, 0] + cc + c.cpu_pct))) / 100.0
        g = self.gateways(s)
        hop = 0.0 if (g is None or z in g) else 0.2
        lat = (self.meas[z, 3] + hop) / max(c.deadline_ms, 1.0) if c.period_ms > 0 else 0.0
        util = (self.meas[z, 0] + cc + c.cpu_pct) / 100.0
        mig = c.state_kb / 512.0 + (0.3 if (s.sb_zone == z and s.sb_ready) else 1.0)
        return (w["health"] * self._health(z) + w["headroom"] * head - w["latency"] * min(lat, 1.0)
                - w["utilization"] * util - w["migration"] * mig / 2.0)

    def _best_target(self, s, exclude=(), need_image=True):
        if need_image and s.sb_type == "none":
            return None
        cands = [z for z in range(self.nz) if self._feasible(s, z, set(exclude))]
        if not cands and s.prio <= 2:
            for z in range(self.nz):                       # try to make room by shedding P3/P4
                if z in exclude or not self.alive[z] or self.decl_lost[z]:
                    continue
                if self._make_room(z, s):
                    if self._feasible(s, z, set(exclude)):
                        cands.append(z)
        if not cands:
            return None
        return max(cands, key=lambda z: self._score(s, z))

    def _make_room(self, z, s):
        zc = self.A.zones[self.zids[z]]; done = False
        for v in sorted([q for q in self.S if q.host == z and q.proc == "RUN" and q.prio >= 3], key=lambda q: -q.prio):
            cc, mc = self._commit(z)
            if self.meas[z, 0] + cc + s.cfg.cpu_pct <= zc.cpu_limit_pct and self.meas[z, 1] + mc + s.cfg.mem_pct <= zc.mem_limit_pct:
                break
            self._shed(v, self.t_now)
            self.meas[z, 0] -= v.cfg.cpu_pct; self.meas[z, 1] -= v.cfg.mem_pct
            done = True
        return done

    def _shed(self, v, t):
        v.proc = "STOPPED"; v.policy = "TERMINATED" if v.cfg.degraded_mode == "terminate" else "SUSPENDED"
        self.cnt["shed"] += 1
        self._log(t, f"CONTROLLED DEGRADATION: {v.policy.lower()} {v.id} (P{v.prio})")

    # ----------------------------------------------------------------------- decisions ---
    def _decide(self, ti, t):
        if not self.monitor_on:
            return
        self.t_now = t
        tm = self.P["timing"]; dp = self.P["detect"]; tick = self.P["sim"]["tick_s"]
        # ---- zone-level declarations ----
        for z in range(self.nz):
            if self.decl_lost[z] and not getattr(self, f"_zh{z}", False) and self._z_has_work(z):
                setattr(self, f"_zh{z}", True)
                if self.conv:
                    self._conv_zone_lost(z, t)
                else:
                    self._prop_zone_lost(z, t)
            if not self.decl_lost[z] and getattr(self, f"_zh{z}", False):
                setattr(self, f"_zh{z}", False)
        # ---- service-level failures ----
        for s in self.S:
            if s.proc in ("CRASHED", "HUNG") and s.plan is None and not s.declared and s.host != CVC and self.alive[s.host]:
                age = t - s.fail_t
                per = max(s.cfg.period_ms / 1000.0, 0.0)
                if self.conv:
                    need = dp["central_hb_miss"] * tick
                elif s.proc == "CRASHED":
                    need = dp["agent_crash_s"]
                else:
                    need = max(0.05, dp["agent_hang_periods"] * per)
                if age >= need:
                    s.declared = True
                    self._detected(t, f"service {s.id} {s.proc.lower()} (after {age:.2f} s)")
                    self._service_failed(s, t)
        if self.proposed:
            self._prop_housekeeping(t)
        # ---- re-protection of standbys ----
        for s in self.S:
            if s.reprotect_at is not None and t >= s.reprotect_at and s.sb_type in ("hot", "warm"):
                s.reprotect_at = None
                if self.conv:
                    z = self.zi[PARTNER[self.zids[s.home]]]
                    if s.host == z:
                        z = s.home
                else:
                    z = self._standby_target(s)
                if z is not None and self.alive[z] and not self.decl_lost[z] and z != s.host or (z == s.host and s.cfg.io_alt_zone is None and z is not None and self.alive[z] and self.proposed and s.sb_type == "warm"):
                    s.sb_zone = z; s.sb_ready = True
                    self._log(t, f"standby of {s.id} established on {self.zname(z)}")

    def _standby_target(self, s):
        if s.cfg.io_zone is None:
            return None
        if s.cfg.io_alt_zone is None:
            return s.host if s.host != CVC and self.alive[s.host] else s.home
        cands = [z for z in (self.zi[s.cfg.io_zone], self.zi[s.cfg.io_alt_zone]) if z != s.host and self.alive[z] and not self.decl_lost[z]]
        return cands[0] if cands else None

    def _z_has_work(self, z):
        return any(s.host == z for s in self.S)

    # ---- conventional --------------------------------------------------------------------
    def _conv_zone_lost(self, z, t):
        tm = self.P["timing"]
        for s in sorted([q for q in self.S if q.host == z and q.plan is None], key=lambda q: q.prio):
            if self.alive[z] and s.proc == "RUN":
                self.cnt["false_failovers"] += 1            # zone isolated, not dead: failover is unnecessary
            sbz = s.sb_zone
            if s.sb_type == "hot" and s.sb_ready and sbz is not None and self.alive[sbz]:
                self._plan(s, t, sbz, t + tm["hot_switch_s"], "FULL", "promote_hot")
            elif s.sb_type == "warm" and s.sb_ready and sbz is not None and self.alive[sbz]:
                self._plan(s, t, sbz, t + self._draw(self.zi_s(s), tm["warm_promote"]), "FULL", "promote_warm")
            elif s.sb_type in ("cold", "warm", "hot"):
                p = self.zi[PARTNER[self.zids[z]]]
                if self.alive[p] and not self.decl_lost[p]:
                    self._plan(s, t, p, t + self._draw(self.zi_s(s), tm["cold_start_other"]), "FULL", "relocate")
        return

    # ---- proposed ------------------------------------------------------------------------
    def _prop_zone_lost(self, z, t):
        tm = self.P["timing"]
        if self.alive[z] and self.link_down[z]:                  # F3 complete: link down, controller alive (CAN alive)
            self._detected(t, f"F3 link failure on {self.zids[z]} (CAN alive, controller alive)")
            for s in self.S:
                if s.host == z and s.proc == "RUN" and s.mode == "FULL" and s.cfg.degraded_mode not in ("terminate", "suspend"):
                    s.mode = "DEG"; s.glitch_until = t + tm["classify_delay_s"]
                    self._log(t, f"LOCAL FALLBACK {s.id}")
            return
        cause = "F5 power" if sum(1 for q in range(self.nz) if self.decl_lost[q]) >= 2 else "F4 controller"
        self._detected(t, f"{cause} loss of zone {self.zids[z]}")
        for s in sorted([q for q in self.S if q.host == z and q.plan is None], key=lambda q: q.prio):
            self._prop_recover(s, t, {z})

    def _prop_recover(self, s, t, exclude):
        tm = self.P["timing"]; cd = tm["classify_delay_s"]; zi = self.zi_s(s)
        if s.cfg.degraded_mode in ("terminate", "suspend") or s.sb_type == "none":
            self._plan(s, t, s.host if s.host != CVC else s.home, t + cd, "TERMINATED" if s.cfg.degraded_mode == "terminate" else "SUSPENDED", "policy")
            s.declared = True
            return
        sbz = s.sb_zone
        if (sbz is not None and s.sb_ready and sbz not in exclude and self.alive[sbz] and not self.decl_lost[sbz]
                and self.io_ok(s, sbz)):
            if s.sb_type == "hot":
                self._plan(s, t, sbz, t + cd * 0 + tm["hot_switch_s"], "FULL", "promote_hot")
            else:
                self._plan(s, t, sbz, t + cd + self._draw(zi, tm["warm_promote"]), "FULL", "promote_warm")
            return
        tg = self._best_target(s, exclude=exclude) if self.io_ok_any(s) else None
        if tg is not None:
            self._plan(s, t, tg, t + cd + self._draw(zi, tm["cold_start_other"]), "FULL", "relocate")
            return
        # not recoverable by migration: defined degraded mode on the central computer
        self._plan(s, t, CVC, t + cd + tm["degraded_switch_s"], "DEG", "degrade")
        s.declared = True

    def io_ok_any(self, s):
        g = self.gateways(s)
        return g is None or len(g) > 0

    def _service_failed(self, s, t):
        tm = self.P["timing"]; zi = self.zi_s(s)
        restart_rd = t + self._draw(zi, tm["restart_same_node"]) + (self.P["timing"]["classify_delay_s"] if self.proposed else 0)
        if self.conv:
            if s.sb_type == "hot" and s.sb_ready and self.alive[s.sb_zone]:
                self._plan(s, t, s.sb_zone, t + tm["hot_switch_s"], "FULL", "promote_hot")
            else:
                self._plan(s, t, s.host, restart_rd, "FULL", "restart")
            return
        # proposed F1: fastest of standby promotion / local restart
        best = ("restart", s.host, restart_rd, "FULL")
        if s.sb_ready and s.sb_zone is not None and self.alive[s.sb_zone] and not self.decl_lost[s.sb_zone] and self.io_ok(s, s.sb_zone):
            pr = t + self.P["timing"]["classify_delay_s"] + (tm["hot_switch_s"] if s.sb_type == "hot" else self._draw(zi, tm["warm_promote"]))
            if pr < best[2]:
                best = ("promote_hot" if s.sb_type == "hot" else "promote_warm", s.sb_zone, pr, "FULL")
        self._plan(s, t, best[1], best[2], best[3], best[0])

    def _prop_housekeeping(self, t):
        tm = self.P["timing"]; dp = self.P["detect"]
        for z in range(self.nz):
            if not self.alive[z]:
                continue
            zc = self.A.zones[self.zids[z]]
            # F2: controlled degradation under resource overload
            if self.f2[z]:
                over = self.cpu_dem[z] > dp["cpu_shed_pct"] or self.mem_dem[z] > dp["mem_shed_pct"]
                if over:
                    run = sorted([q for q in self.S if q.host == z and q.proc == "RUN" and q.prio >= 3], key=lambda q: -q.prio)
                    if run:
                        v = run[0]; self._shed(v, t)
                        self.cpu_dem[z] -= v.cfg.cpu_pct; self.mem_dem[z] -= v.cfg.mem_pct
                        self.holdoff[z] = t + self.P["predictor"]["holdoff_s"]
                    elif self.cpu_dem[z] > dp["cpu_shed_pct"] or self.mem_dem[z] > dp["mem_shed_pct"]:
                        # nothing left to shed: evacuate the most critical relocatable service (class A/B only)
                        movable = sorted([q for q in self.S if q.host == z and q.proc == "RUN" and q.plan is None
                                          and q.cfg.recoverability in ("A", "B") and q.sb_type != "none"], key=lambda q: q.prio)
                        if movable:
                            q = movable[0]
                            tg = self._best_target(q, exclude={z})
                            if tg is not None:
                                self._prop_recover(q, t, {z})
                else:
                    pass
                if self.meas[z, 0] < dp["cpu_clear_pct"] and self.meas[z, 1] < dp["mem_clear_pct"] and self.cnt_cpu[z] == 0 and self.cnt_mem[z] == 0:
                    self.f2[z] = False
            # resume services stopped by policy when resources are back
            if not self.f2[z] and self.meas[z, 0] < dp["cpu_clear_pct"] and self.meas[z, 1] < dp["mem_clear_pct"]:
                for v in self.S:
                    if v.proc == "STOPPED" and v.home == z and v.plan is None and v.host == z and self.alive[z] and t > self.t0:
                        self._plan(v, t, z, t + self._draw(self.zi_s(v), tm["restart_same_node"]), "FULL", "resume")
                        self.cnt["resumed"] += 1
                        break
            # F3: network degradation -> local fallback, revert when clean
            if self.f3[z]:
                for s in self.S:
                    if s.host == z and s.proc == "RUN" and s.mode == "FULL" and s.cfg.period_ms > 0 and s.pmiss > 0.3 \
                            and s.cfg.degraded_mode not in ("terminate", "suspend"):
                        s.mode = "DEG"; self._log(t, f"LOCAL FALLBACK {s.id} (F3)")
                if self.cnt_net[z] == 0 and self.ok_ticks[z] >= 30 and not self.link_down[z]:
                    self.f3[z] = False
                    for s in self.S:
                        if s.host == z and s.mode == "DEG" and s.proc == "RUN" and self.io_ok(s, z) and not s.io_failed:
                            s.mode = "FULL"
            # F6: I/O invalid -> degraded mode (migration cannot restore a sensor)
            for s in self.S:
                if s.io_failed and s.host == z and s.mode == "FULL" and s.proc == "RUN" and t - s.io_fail_t >= dp["io_invalid_s"]:
                    self._detected(t, f"F6 I/O loss of {s.id}")
                    s.mode = "DEG"; s.glitch_until = t + tm["classify_delay_s"]
        # safety net: a running service that lost its I/O path (gateway zone dead) goes to its degraded mode
        for s in self.S:
            if s.plan is None and s.proc == "RUN" and s.mode == "FULL" and s.host != CVC and self.alive[s.host] \
                    and not s.io_failed and not self.io_ok(s, s.host):
                if not hasattr(s, "_io_lost_t") or s._io_lost_t is None:
                    s._io_lost_t = t
                elif t - s._io_lost_t >= dp["io_invalid_s"] and not self.link_down[s.host]:
                    self._plan(s, t, CVC, t + tm["classify_delay_s"] + tm["degraded_switch_s"], "DEG", "degrade")
                    s._io_lost_t = None
            else:
                s._io_lost_t = None
        # degraded substitutes on CVC / relocated services return home when home zone is stable
        for s in self.S:
            if s.plan is None and s.host != s.home and s.proc == "RUN" and not s.io_failed:
                hz = s.home
                if self.alive[hz] and not self.decl_lost[hz] and (t - self.healthy_since[hz]) >= tm["failback_hold_s"] and not self.alarm[hz]:
                    if s.sb_type == "none" and s.host == CVC:
                        continue
                    self._plan(s, t, hz, t + tm["classify_delay_s"] + self._draw(self.zi_s(s), tm["cold_start_other"]), "FULL", "failback")

    # ------------------------------------------------------------------------- watchdog ---
    def _hot_watchdog(self, t):
        if not self.monitor_on:
            return
        hp = self.P["detect"]["hot_peer_periods"]
        for s in self.S:
            if s.sb_type == "hot" and s.sb_ready and s.plan is None and s.proc in ("CRASHED", "HUNG", "HOSTDOWN"):
                sb = s.sb_zone
                if sb is None or not self.alive[sb]:
                    continue
                if sb == s.host and s.proc == "HOSTDOWN":
                    continue
                if t - s.fail_t >= max(0.03, hp * s.cfg.period_ms / 1000.0):
                    if self.conv or self.io_ok(s, sb):
                        self._detected(t, f"hot-peer watchdog: {s.id} {s.proc.lower()}")
                        self._plan(s, t, sb, t + self.P["timing"]["hot_switch_s"], "FULL", "promote_hot")
                        s.declared = True

    # ---------------------------------------------------------------------------- run -----
    def run(self):
        dt = self.dt; tn = self.tick_n; i0 = int(self.t0 / dt)
        for k in range(self.n):
            t = k * dt
            self.t_now = t
            self._events(t)
            if k % tn == 0:
                ti = k // tn
                self._plant(ti, t)
                self._monitor(ti, t)
                self._predict(ti, t)
                self._track_health(t)
                self._decide(ti, t)
            self._hot_watchdog(t)
            self._progress(t)
            for j, s in enumerate(self.S):
                c = self.out_code(s, t)
                self.codes[j, k] = c
                if k >= i0 and s.cfg.period_ms > 0 and c != POL:
                    jobs = dt / (s.cfg.period_ms / 1000.0)
                    self.tot_jobs[j] += jobs
                    self.miss_jobs[j] += jobs * (1.0 if c == NONE else (s.pmiss if c in (FULL, IMP) else (s.pmiss if s.mode == "DEG" and s.pmiss > 0 and s.host != CVC else 0.0)))
        return self

    # ------------------------------------------------------------------------ summary ----
    def summarize(self):
        dt = self.dt; i0 = int(self.t0 / dt); n = self.n
        rows = []
        valid = (self.codes == FULL) | (self.codes == DEG) | (self.codes == POL)
        for j, s in enumerate(self.S):
            v = valid[j, i0:]
            inv = ~v
            longest = cur = 0
            for x in inv:
                cur = cur + 1 if x else 0
                if cur > longest: longest = cur
            first_inv = np.argmax(inv) if inv.any() else None
            if first_inv is None:
                rec = 0.0; recovered = True
            else:
                after = np.where(v[first_inv:])[0]
                recovered = len(after) > 0
                rec = (first_inv + (after[0] if recovered else len(v) - first_inv)) * dt
            rows.append(dict(service=s.id, priority=s.cfg.priority, cls=s.cfg.recoverability, zone=s.cfg.zone,
                             interruption_s=longest * dt, recovery_s=rec, recovered=recovered, invalid_s=float(inv.sum()) * dt,
                             full_s=float((self.codes[j, i0:] == FULL).sum()) * dt, degraded_s=float((self.codes[j, i0:] == DEG).sum()) * dt,
                             policy_s=float((self.codes[j, i0:] == POL).sum()) * dt,
                             dmr=(self.miss_jobs[j] / self.tot_jobs[j]) if self.tot_jobs[j] > 0 else np.nan,
                             max_downtime_s=s.cfg.max_downtime_ms / 1000.0))
        ages = [a for _, a in self.state_age]
        dpri = [r for r in rows if r["priority"] in ("P0", "P1")]
        run = dict(
            fault=self.F["id"], strategy=self.strat, seed=self.seed, t_fault=self.t0,
            fault_zone=self.zids[self.f_zone] if self.f_zone is not None else "", fault_service=self.f_svc or "",
            detection_s=(self.first_detect - self.t0) if self.first_detect is not None else np.nan,
            first_detection=self.first_class or "",
            p0_interruption_s=max(r["interruption_s"] for r in rows if r["priority"] == "P0"),
            p1_interruption_s=max(r["interruption_s"] for r in rows if r["priority"] == "P1"),
            p0p1_valid_frac=1 - np.mean([r["invalid_s"] for r in dpri]) / ((n - i0) * dt),
            dmr_p0p1=np.nanmean([r["dmr"] for r in dpri]),
            dmr_all=np.nanmean([r["dmr"] for r in rows]),
            degraded_s=sum(r["degraded_s"] for r in rows), policy_s=sum(r["policy_s"] for r in rows),
            state_age_mean_s=np.mean(ages) if ages else np.nan, state_age_max_s=max(ages) if ages else np.nan,
            alarm_lead_s=(self.die_at[self.f_zone] - self.alarm_t[self.f_zone]) if (self.kind == "ctrl_fail_pre" and self.alarm_t[self.f_zone] is not None) else np.nan,
            alarms=sum(1 for a in self.alarm_t if a is not None),
            cpu_mean=self.util_sum[:, 0].mean() / max(self.util_n, 1), mem_mean=self.util_sum[:, 1].mean() / max(self.util_n, 1),
            standby_cpu=float(np.mean(self.cpu_ovh)), standby_mem=float(np.mean(self.mem_ovh)), sync_mbps=float(np.sum(self.sync_mbps)),
            **self.cnt)
        return run, rows
