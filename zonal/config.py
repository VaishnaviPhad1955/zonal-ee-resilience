"""Load and validate the architecture and service manifest."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
PRIORITY = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "P4": 4}


@dataclass
class Zone:
    id: str
    name: str
    pos: tuple
    ambient_c: float
    power_domain: str
    capabilities: list
    cpu_limit_pct: float
    mem_limit_pct: float
    os_cpu_pct: float
    os_mem_pct: float
    thermal_tau_s: float
    thermal_k: float


@dataclass
class Service:
    id: str
    zone: str
    priority: str
    period_ms: float
    deadline_ms: float
    wcet_ms: float
    cpu_pct: float
    mem_pct: float
    stateful: bool
    state_kb: float
    io_zone: str | None
    io_alt_zone: str | None
    needs: list
    backup: str
    max_downtime_ms: float
    degraded_mode: str

    @property
    def prio(self) -> int:
        return PRIORITY[self.priority]

    @property
    def recoverability(self) -> str:
        """A software only | B dual-wired I/O | C single-wired I/O (lost with its zone)."""
        if self.io_zone is None:
            return "A"
        return "B" if self.io_alt_zone else "C"


@dataclass
class Arch:
    raw: dict
    zones: dict = field(default_factory=dict)
    services: dict = field(default_factory=dict)

    @property
    def zone_ids(self):
        return list(self.zones)

    @property
    def service_ids(self):
        return list(self.services)

    def services_in(self, zone_id):
        return [s for s in self.services.values() if s.zone == zone_id]


def load(arch_path=None, svc_path=None) -> Arch:
    arch_path = Path(arch_path or ROOT / "config" / "architecture.yaml")
    svc_path = Path(svc_path or ROOT / "config" / "services.yaml")
    a = yaml.safe_load(arch_path.read_text())["architecture"]
    sv = yaml.safe_load(svc_path.read_text())["services"]
    d = a["zone_defaults"]
    A = Arch(raw=a)
    for z in a["zones"]:
        A.zones[z["id"]] = Zone(
            id=z["id"], name=z["name"], pos=tuple(z["pos"]), ambient_c=z["ambient_c"],
            power_domain=z["power_domain"], capabilities=list(z["capabilities"]),
            cpu_limit_pct=d["cpu_limit_pct"], mem_limit_pct=d["mem_limit_pct"],
            os_cpu_pct=d["os_cpu_pct"], os_mem_pct=d["os_mem_pct"],
            thermal_tau_s=d["thermal_tau_s"], thermal_k=d["thermal_k_c_per_cpu_pct"])
    for s in sv:
        A.services[s["id"]] = Service(
            id=s["id"], zone=s["zone"], priority=s["priority"], period_ms=s["period_ms"],
            deadline_ms=s["deadline_ms"], wcet_ms=s["wcet_ms"], cpu_pct=s["cpu_pct"],
            mem_pct=s["mem_pct"], stateful=s["stateful"], state_kb=s["state_kb"],
            io_zone=s["io_zone"], io_alt_zone=s["io_alt_zone"], needs=list(s["needs"]),
            backup=s["backup"], max_downtime_ms=s["max_downtime_ms"], degraded_mode=s["degraded_mode"])
    validate(A)
    return A


def validate(A: Arch) -> None:
    """Fail loudly on an inconsistent specification."""
    zs = set(A.zones)
    for s in A.services.values():
        assert s.zone in zs, f"{s.id}: unknown zone {s.zone}"
        assert s.io_zone is None or s.io_zone in zs, f"{s.id}: unknown io_zone"
        assert s.io_alt_zone is None or s.io_alt_zone in zs, f"{s.id}: unknown io_alt_zone"
        assert s.priority in PRIORITY, f"{s.id}: bad priority"
        assert set(s.needs) <= set(A.zones[s.zone].capabilities), f"{s.id}: home zone lacks {s.needs}"
        assert s.backup in ("none", "cold", "warm", "hot"), f"{s.id}: bad backup type"
        if s.period_ms > 0:
            assert s.wcet_ms <= s.deadline_ms, f"{s.id}: WCET exceeds deadline"
    for z in A.zones.values():
        cpu = z.os_cpu_pct + sum(s.cpu_pct for s in A.services_in(z.id))
        mem = z.os_mem_pct + sum(s.mem_pct for s in A.services_in(z.id))
        assert cpu < z.cpu_limit_pct and mem < z.mem_limit_pct, f"{z.id}: nominal load above limit"
