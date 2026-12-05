"""Load params.yaml and faults.yaml."""
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]

def load(path=None):
    return yaml.safe_load(Path(path or ROOT / "config" / "params.yaml").read_text())

def load_faults(path=None):
    F = yaml.safe_load(Path(path or ROOT / "config" / "faults.yaml").read_text())["faults"]
    return {f["id"]: f for f in F}
