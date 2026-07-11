"""Path resolution for local repo vs Lambda package layout."""
from __future__ import annotations

import os
from pathlib import Path

# This file: .../app/agent_curation/paths.py
_HERE = Path(__file__).resolve().parent


def in_lambda() -> bool:
    return bool(os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))


def package_root() -> Path:
    """services/api (local) or /var/task (Lambda) — parent of app/."""
    # parents[0]=agent_curation, [1]=app, [2]=package root
    return _HERE.parents[2]


def repo_root() -> Path | None:
    """maliburoad repo root when running from a checkout; None in Lambda zip."""
    if in_lambda():
        return None
    # agent_curation → app → api → services → maliburoad
    candidate = _HERE.parents[4]
    if (candidate / "services" / "api").exists() or (candidate / "infra").exists():
        return candidate
    # alternate: sometimes cwd layout
    alt = _HERE.parents[3]
    if (alt / "services" / "api").exists():
        return alt
    return candidate


def flags_path() -> Path | None:
    root = repo_root()
    if root is None:
        return None
    return root / "infra" / "green" / "AGENT-CURATION-FLAGS.json"


def char_ref_preview_dir() -> Path:
    """Local Principal/agent character-ref preview (not auto-published)."""
    root = repo_root()
    if root is not None:
        return root / "infra" / "green" / "char-ref-preview"
    return Path("/tmp/char-ref-preview")


def status_path() -> Path:
    root = repo_root()
    if root is not None:
        return root / "infra" / "green" / "LATEST-AGENT-CURATION.json"
    return Path("/tmp/LATEST-AGENT-CURATION.json")


def local_catalog_candidates() -> list[Path]:
    pkg = package_root()
    paths = [pkg / "data" / "fan-catalog.json"]
    root = repo_root()
    if root is not None:
        paths.extend(
            [
                root / "services" / "api" / "data" / "fan-catalog.json",
                root / "hub" / "data" / "fan-catalog.json",
            ]
        )
    seen: set[str] = set()
    out: list[Path] = []
    for p in paths:
        s = str(p)
        if s not in seen:
            seen.add(s)
            out.append(p)
    return out
