"""唯一 target-content write boundary."""

import hashlib
from pathlib import Path
from typing import Any, Mapping

from core.git import GitAdapter
from core.state import SyncStateStore
from executor.git import GitExecutor
from rpc.dispatcher import RpcService

from runtime.services.base import RuntimeContext, params_object
from runtime.services.check import evaluate_check


class SyncService(RpcService):
    namespace = "sync"

    def __init__(self, context: RuntimeContext) -> None:
        super().__init__()
        self._context = context

    def methods(self) -> Mapping[str, Any]:
        return {"run": self.run}

    def run(self, params: Any) -> dict:
        values = params_object(params)
        checked = evaluate_check(self._context, values)
        topology = checked.topology
        settings = checked.settings
        plan = checked.plan
        validation = checked.validation
        report = checked.report
        force = bool(values.get("force"))
        apply = bool(values.get("apply"))
        if validation.has_errors:
            return self._outcome("blocked", plan, report, validation, reason="policy_errors")
        if not validation.valid and not force:
            return self._outcome("approval_required", plan, report, validation, reason="policy_warnings")
        if not apply:
            return self._outcome("checked", plan, report, validation, reason="awaiting_apply")
        if not values.get("approval"):
            return self._outcome("approval_required", plan, report, validation, reason="missing_approval")

        expected_plan_hash = values.get("plan_hash")
        if not isinstance(expected_plan_hash, str) or not expected_plan_hash:
            return self._outcome("approval_required", plan, report, validation, reason="missing_plan_hash")
        if expected_plan_hash != checked.plan_hash:
            return self._outcome("stale", plan, report, validation, reason="plan_hash_mismatch")
        expected_source = GitAdapter().rev_parse_head(plan.source)
        if expected_source != plan.source_commit:
            return self._outcome("stale", plan, report, validation, reason="source_changed_before_apply")
        try:
            result = GitExecutor().apply(
                plan,
                settings,
                backup_branch=settings.behavior.create_backup_branch,
            )
            verification = self._verify(plan)
            state = "verified" if verification["passed"] else "verification_failed"
            outcome = {
                "state": state,
                "reason_code": "sync_verified" if verification["passed"] else "target_transition_mismatch",
                "target": plan.target_name,
                "apply": True,
                "execution": result,
                "verification": verification,
                "recovery": None if verification["passed"] else {
                    "class": "approval_required",
                    "completed_actions": verification["completed"],
                    "unfinished_actions": verification["unfinished"],
                    "next_safe_observation": verification["next_safe_observation"],
                },
            }
            if verification["passed"]:
                self._write_state(topology, plan, validation, result, verification)
            return {"report": report, "outcome": outcome}
        except Exception as exc:
            return {
                "report": report,
                "outcome": {
                    "state": "failed",
                    "reason_code": "execution_failed",
                    "target": plan.target_name,
                    "apply": True,
                    "error": str(exc),
                    "recovery": {
                        "class": "approval_required",
                        "completed_actions": [],
                        "unfinished_actions": self._action_paths(plan),
                        "next_safe_observation": f"rerun check.run for target {plan.target_name} before retrying sync",
                    },
                },
            }

    @staticmethod
    def _action_paths(plan) -> list[str]:
        return sorted({
            str(path)
            for paths in plan.actions.values()
            for path in paths
        })

    @staticmethod
    def _verify(plan) -> dict:
        mismatches = []
        completed = []
        unfinished = []
        for rel in plan.actions.get("A", []) + plan.actions.get("M", []):
            source = plan.source / rel
            dest = plan.dest / rel
            if not dest.exists() or not source.exists() or source.read_bytes() != dest.read_bytes():
                mismatches.append(str(rel))
                unfinished.append(str(rel))
            else:
                completed.append(str(rel))
        for rel in plan.actions.get("D", []):
            if (plan.dest / rel).exists():
                mismatches.append(str(rel))
                unfinished.append(str(rel))
            else:
                completed.append(str(rel))
        return {
            "passed": not mismatches,
            "mismatches": mismatches,
            "checked": len(plan.sync_files),
            "completed": completed,
            "unfinished": unfinished,
            "next_safe_observation": f"rerun check.run for target {plan.target_name} before retrying sync",
        }

    @staticmethod
    def _outcome(state: str, plan, report: dict, validation, reason: str) -> dict:
        return {
            "report": report,
            "outcome": {
                "state": state,
                "reason_code": reason,
                "target": plan.target_name,
                "apply": False,
                "verification": {"performed": False},
                "validation": validation.to_dict(),
            },
        }

    @staticmethod
    def _managed_paths(plan) -> list[str]:
        return [
            str(rel)
            for rel in plan.sync_files
            if (plan.source / rel).is_file() and (plan.dest / rel).is_file()
        ]

    @staticmethod
    def _hash_paths(root: Path, paths: list[str]) -> dict[str, str]:
        hashes: dict[str, str] = {}
        for relative in paths:
            file_path = root / relative
            digest = hashlib.sha256()
            with file_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            hashes[relative] = f"sha256:{digest.hexdigest()}"
        return hashes

    @staticmethod
    def _write_state(topology, plan, validation, result, verification) -> None:
        SyncStateStore(topology.git_internal).record_sync(
            plan.target_name,
            source_commit=plan.source_commit,
            files_synced=result.get("files_copied", 0),
            files_deleted=result.get("files_deleted", 0),
            file_hashes=SyncService._hash_paths(plan.dest, SyncService._managed_paths(plan)),
            verified=verification["passed"],
            checks_passed=bool(validation.valid),
        )
