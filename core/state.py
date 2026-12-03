"""Managed persistence for sync verification cache (sync-worktree.state.json)."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


class SyncStateStore:
    """Single owner boundary for reading and updating sync-worktree.state.json."""

    FILENAME = "sync-worktree.state.json"

    def __init__(self, git_internal: Path) -> None:
        self.git_internal = git_internal
        self.path = git_internal / self.FILENAME

    def load(self) -> Dict[str, Any]:
        """Load state JSON safely, returning an empty dict if missing or malformed."""
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def target_hashes(self, target_name: str) -> Dict[str, str]:
        """Return persisted sha256 file hashes for a target, if available."""
        data = self.load()
        candidates = [
            data.get("last_sync", {}).get(target_name, {}).get("file_hashes", {}),
            data.get("targets", {}).get(target_name, {}).get("file_hashes", {}),
            data.get("file_hashes", {}),
        ]
        for candidate in candidates:
            if isinstance(candidate, dict):
                return {str(k): str(v) for k, v in candidate.items()}
        return {}

    def record_sync(
        self,
        target_name: str,
        *,
        source_commit: str,
        files_synced: int,
        files_deleted: int,
        file_hashes: Dict[str, str],
        verified: bool,
        checks_passed: bool,
    ) -> None:
        """Persist verified sync evidence for a target."""
        state = self.load()
        timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        last_sync = state.setdefault("last_sync", {})
        if not isinstance(last_sync, dict):
            last_sync = {}
            state["last_sync"] = last_sync
        last_sync[target_name] = {
            "timestamp": timestamp,
            "source_commit": source_commit,
            "files_synced": files_synced,
            "files_deleted": files_deleted,
            "file_hashes": file_hashes,
            "verified": verified,
        }
        state["last_run"] = {
            "timestamp": timestamp,
            "mode": "apply",
            "checks_passed": bool(checks_passed),
            "target": target_name,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
