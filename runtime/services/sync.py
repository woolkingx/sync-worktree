"""唯一 target-content write boundary."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import policy  # noqa: F401

from config.loader import load_all
from executor.git import GitExecutor
from planner.compute import compute_plan
from planner.identity import plan_hash
from policy.base import PolicyContext, PolicyEngine, load_policies
from reporting.json_reporter import JSONReporter
from rpc.dispatcher import RpcService
from rpc.errors import INVALID_PARAMS, RpcBoundaryError

from runtime.services.base import RuntimeContext, params_object


class SyncService(RpcService):
    namespace = "sync"

    def __init__(self, context: RuntimeContext) -> None:
        super().__init__()
        self._context = context

    def methods(self) -> Mapping[str, Any]:
        return {"run": self.run}

    def _prepare(self, values: dict):
        topology = self._context.topology(values)
        rule, settings = load_all(topology, cli_overrides={})
        target = self._context.require_string(values, "target")
        plan = compute_plan(topology, rule, settings, target, source_override=values.get("source"))
        if plan is None:
            raise RpcBoundaryError(INVALID_PARAMS, f"unable to compute plan for target: {target}")
        context = PolicyContext(
            operation="sync",
            target_name=target,
            target_config=plan.target_config,
            source_path=plan.source,
            dest_path=plan.dest,
            source_branch=plan.source_branch,
            dest_branch=plan.dest_branch,
            sync_files=plan.sync_files,
            excluded_files=plan.excluded_files,
            actions=plan.actions,
            git_state={"source_commit": plan.source_commit, "source_branch": plan.source_branch},
            policy_params={},
        )
        validation = PolicyEngine(load_policies(rule, target)).validate(context, strict=False)
        report = json.loads(JSONReporter().format(plan, validation, settings, full=bool(values.get("full"))))
        return topology, settings, plan, validation, report

    def run(self, params: Any) -> dict:
        values = params_object(params)
        topology, settings, plan, validation, report = self._prepare(values)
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
        actual_plan_hash = plan_hash(plan)
        if expected_plan_hash != actual_plan_hash:
            return self._outcome("stale", plan, report, validation, reason="plan_hash_mismatch")
        expected_source = self._git_head(plan.source)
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
    def _git_head(path: Path) -> str:
        import subprocess
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, capture_output=True, text=True, check=False)
        return result.stdout.strip()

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
        path = topology.git_internal / "sync-worktree.state.json"
        state = {}
        if path.exists():
            try:
                state = json.loads(path.read_text())
            except (OSError, json.JSONDecodeError):
                state = {}
        timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        last_sync = state.setdefault("last_sync", {})
        last_sync[plan.target_name] = {
            "timestamp": timestamp,
            "source_commit": plan.source_commit,
            "files_synced": result.get("files_copied", 0),
            "files_deleted": result.get("files_deleted", 0),
            "file_hashes": SyncService._hash_paths(plan.dest, SyncService._managed_paths(plan)),
            "verified": verification["passed"],
        }
        state["last_run"] = {
            "timestamp": timestamp,
            "mode": "apply",
            "checks_passed": bool(validation.valid),
            "target": plan.target_name,
        }
        path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
