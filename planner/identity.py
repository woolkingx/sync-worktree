"""Deterministic identity for one checked sync plan."""

import hashlib
import json
from pathlib import Path
from typing import Any

from planner.plan import SyncPlan


def plan_identity(plan: SyncPlan) -> dict[str, Any]:
    action_paths = {
        code: sorted(str(path) for path in plan.actions.get(code, []))
        for code in sorted(plan.actions)
    }
    source_paths = sorted(str(path) for path in plan.sync_files)
    observed_paths = sorted(
        set(source_paths)
        | {path for paths in action_paths.values() for path in paths}
    )
    return {
        "target": plan.target_name,
        "source": str(plan.source),
        "dest": str(plan.dest),
        "source_commit": plan.source_commit,
        "source_branch": plan.source_branch,
        "dest_branch": plan.dest_branch,
        "sync_files": source_paths,
        "excluded_files": sorted(str(path) for path in plan.excluded_files),
        "actions": action_paths,
        "source_fingerprints": _fingerprints(plan.source, observed_paths),
        "dest_fingerprints": _fingerprints(plan.dest, observed_paths),
    }


def plan_hash(plan: SyncPlan) -> str:
    payload = json.dumps(
        plan_identity(plan),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _fingerprints(root: Path, paths: list[str]) -> dict[str, str]:
    return {path: _fingerprint(root / path) for path in paths}


def _fingerprint(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return "missing"
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()
