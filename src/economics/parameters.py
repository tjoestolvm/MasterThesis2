"""Economic parameters: every value carries its unit, source and evidence status.

A parameter is a JSON object {"value", "unit", "source", "status"}. Status is one
of literature, data, assumption, scenario or missing. Only `missing` may have a
null value or empty source; the runner refuses to calculate while any remain.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path

STATUSES = {"literature", "data", "assumption", "scenario", "missing"}


@dataclass(frozen=True)
class Parameter:
    name: str
    value: object
    unit: str
    source: str
    status: str


def _check(name, raw):
    missing_keys = {"value", "unit", "source", "status"} - set(raw)
    if missing_keys:
        raise ValueError(f"{name}: missing keys {sorted(missing_keys)}")
    p = Parameter(name, raw["value"], raw["unit"], raw["source"], raw["status"])
    if p.status not in STATUSES:
        raise ValueError(f"{name}: unknown status '{p.status}'")
    if p.status == "missing":
        return p
    if p.value is None or not str(p.source).strip():
        raise ValueError(f"{name}: a {p.status} value needs a value and a source")
    values = p.value if isinstance(p.value, list) else [p.value]
    if not values or any(isinstance(v, bool) or not isinstance(v, (int, float))
                         or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError(f"{name}: values must be finite and nonnegative")
    return p


def _flatten(tree, prefix=""):
    out = {}
    for key, raw in tree.items():
        name = f"{prefix}{key}"
        if key.startswith("_"):
            continue  # comments
        if isinstance(raw, dict) and "value" in raw:
            out[name] = _check(name, raw)
        elif isinstance(raw, dict):
            out.update(_flatten(raw, name + "."))
        else:
            raise ValueError(f"{name}: expected a parameter object")
    return out


def load_parameters(*paths):
    """Return {dotted.name: Parameter} from one or more JSON files; names must not clash."""
    params = {}
    for path in paths:
        flat = _flatten(json.loads(Path(path).read_text(encoding="utf-8")))
        clash = set(flat) & set(params)
        if clash:
            raise ValueError(f"Duplicate parameters: {sorted(clash)}")
        params.update(flat)
    return params


def missing(params):
    return sorted(name for name, p in params.items() if p.status == "missing")


def value(params, name):
    p = params[name]
    if p.status == "missing":
        raise ValueError(f"Parameter {name} is missing")
    return p.value
