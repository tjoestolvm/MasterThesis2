"""
Provenance sidecars for raw downloads.

Every raw artefact gets a `<name>.meta.json` next to it recording where it came
from, when, and what it contained. Without this, "the raw data is from 2021-2025"
is a claim in a markdown file rather than a property of the repository -- and that
claim was already wrong once (`docs/01_datakatalog.md` said 2021-2025 while
`barentswatch.py` defaulted to 2023).

Sidecars are gitignored along with the rest of `data/`, so they are not a
substitute for the decision log. They exist so that an examiner re-running the
pipeline can tell whether the bytes they hold match the bytes the results were
built from.

    from src.fetch._provenance import write_raw, write_manifest

    write_raw(path, response.content, source="BarentsWatch fishhealth",
              url=DOWNLOAD_URL, params=params, n_records=len(df))
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "MANIFEST.csv"

# Secrets must never reach a sidecar. Any param whose name contains one of these
# is redacted rather than dropped, so the shape of the request is still visible.
_SECRET_HINTS = ("secret", "token", "password", "client_id", "apikey", "api_key", "key")


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() or None
    except Exception:
        return None


def _redact(params: dict[str, Any] | None) -> dict[str, Any] | None:
    if not params:
        return params
    return {
        k: ("<redacted>" if any(h in k.lower() for h in _SECRET_HINTS) else v)
        for k, v in params.items()
    }


def _versions() -> dict[str, str]:
    v = {"python": platform.python_version()}
    for mod in ("pandas", "requests", "pyarrow", "geopandas"):
        try:
            v[mod] = __import__(mod).__version__
        except Exception:
            pass
    return v


def _calling_script() -> str | None:
    """Path of the module that called write_raw, relative to ROOT."""
    import inspect
    for frame in inspect.stack()[1:]:
        f = Path(frame.filename).resolve()
        if f != Path(__file__).resolve() and ROOT in f.parents:
            return str(f.relative_to(ROOT)).replace("\\", "/")
    return None


def write_raw(
    path: Path,
    content: bytes,
    *,
    source: str,
    url: str,
    params: dict[str, Any] | None = None,
    n_records: int | None = None,
    columns: list[str] | None = None,
    auth_required: bool = False,
    note: str | None = None,
) -> Path:
    """Write raw bytes verbatim plus a provenance sidecar. Returns the sidecar path.

    `content` must be the unmodified response body. Do not pass a re-serialised
    DataFrame: a pandas round-trip silently re-infers dtypes, which is exactly how
    `Lusegrense uke` ended up object in three years and float64 in two.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)

    meta = {
        "artefact": path.name,
        "source_name": source,
        "endpoint_url": url,
        "request_params": _redact(params),
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "n_records": n_records,
        "columns": columns,
        "auth_required": auth_required,
        # The script that produced the artefact, not the artefact's own path.
        "script": _calling_script(),
        "versions": _versions(),
        "note": note,
    }
    meta_path = path.with_suffix(path.suffix + ".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta_path


def write_manifest() -> Path:
    """Aggregate every sidecar in data/raw into one manifest table."""
    import pandas as pd

    rows = []
    for meta_path in sorted(RAW.glob("**/*.meta.json")):
        try:
            m = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        rows.append({
            "artefact": m.get("artefact"),
            "source_name": m.get("source_name"),
            "fetched_at_utc": m.get("fetched_at_utc"),
            "sha256": m.get("sha256"),
            "bytes": m.get("bytes"),
            "n_records": m.get("n_records"),
            "git_commit": m.get("git_commit"),
            "endpoint_url": m.get("endpoint_url"),
        })
    df = pd.DataFrame(rows)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(MANIFEST, index=False, encoding="utf-8")
    return MANIFEST


def verify(path: Path) -> bool:
    """True if the file on disk still matches the hash recorded in its sidecar."""
    meta_path = path.with_suffix(path.suffix + ".meta.json")
    if not meta_path.exists():
        return False
    m = json.loads(meta_path.read_text(encoding="utf-8"))
    return hashlib.sha256(path.read_bytes()).hexdigest() == m.get("sha256")


if __name__ == "__main__":
    print(f"Wrote {write_manifest()}")
